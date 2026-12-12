from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from kubernetes import client as k8s
from kubernetes.client.exceptions import ApiException

from app.main import app
from app.api.routes import nodes, pods
from app.core.errors import get_kubernetes_message, get_resource_name
from app.services import kubernetes_service

client = TestClient(app)


# Nodes

def make_node(conditions=None, addresses=None):
    return SimpleNamespace(
        metadata=SimpleNamespace(name="worker-01", labels=None),
        status=SimpleNamespace(
            conditions=conditions,
            addresses=addresses,
            node_info=SimpleNamespace(kubelet_version="v1.31.2")
        )
    )


def get_single_node(monkeypatch, node):
    api = MagicMock()
    api.list_node.return_value = SimpleNamespace(items=[node])
    monkeypatch.setattr(nodes, "get_core_v1_api", lambda: api)

    response = client.get("/api/v1/cluster/nodes")

    assert response.status_code == 200

    return response.json()[0]


@pytest.mark.parametrize("conditions, expected", [
    # The kubelet stopped reporting, so Kubernetes does not know
    ([SimpleNamespace(type="Ready", status="Unknown")], "Unknown"),
    # No Ready condition reported yet
    (None, "Unknown"),
    # Other conditions come before Ready
    (
        [
            SimpleNamespace(type="MemoryPressure", status="False"),
            SimpleNamespace(type="Ready", status="True")
        ],
        "Ready"
    ),
])
def test_node_status(monkeypatch, conditions, expected):
    node = get_single_node(monkeypatch, make_node(conditions=conditions))

    assert node["status"] == expected


def test_node_internal_ip_is_chosen_over_other_addresses(monkeypatch):
    node = get_single_node(monkeypatch, make_node(addresses=[
        SimpleNamespace(type="Hostname", address="worker-01"),
        SimpleNamespace(type="ExternalIP", address="203.0.113.5"),
        SimpleNamespace(type="InternalIP", address="192.168.1.10")
    ]))

    assert node["internal_ip"] == "192.168.1.10"


def test_node_without_addresses_or_roles(monkeypatch):
    node = get_single_node(monkeypatch, make_node())

    assert node["internal_ip"] is None
    assert node["roles"] == []


# Pod details

def test_container_without_state_is_unknown(monkeypatch):
    pod = SimpleNamespace(
        metadata=SimpleNamespace(name="web", namespace="default"),
        spec=SimpleNamespace(
            node_name=None,
            containers=[SimpleNamespace(name="app", image="example/app:1.0")]
        ),
        status=SimpleNamespace(
            phase="Pending",
            pod_ip=None,
            start_time=None,
            conditions=None,
            container_statuses=[
                SimpleNamespace(
                    name="app",
                    ready=False,
                    restart_count=0,
                    state=None,
                    last_state=None
                )
            ]
        )
    )
    api = MagicMock()
    api.read_namespaced_pod.return_value = pod
    monkeypatch.setattr(pods, "get_core_v1_api", lambda: api)

    container = client.get("/api/v1/cluster/pods/default/web").json()["containers"][0]

    assert container["state"] == "unknown"
    assert container["last_termination_reason"] is None


# Error helpers

def test_resource_name_without_route_tags():
    request = SimpleNamespace(scope={"route": SimpleNamespace(tags=[])})

    assert get_resource_name(request) == "this resource"


@pytest.mark.parametrize("body", [None, "not json", "[]", '{"kind": "Status"}'])
def test_kubernetes_message_falls_back_to_default(body):
    error = ApiException(status=400, reason="Bad Request")
    error.body = body

    assert get_kubernetes_message(error) == "Invalid request to the Kubernetes API"


# Kubernetes config loading

@pytest.mark.parametrize("in_cluster, expected", [
    (True, "incluster"),
    (False, "kubeconfig"),
])
def test_config_source_depends_on_environment(monkeypatch, in_cluster, expected):
    calls = []
    monkeypatch.setattr(
        kubernetes_service.config,
        "load_incluster_config",
        lambda client_configuration: calls.append("incluster")
    )
    monkeypatch.setattr(
        kubernetes_service.config,
        "load_kube_config",
        lambda client_configuration: calls.append("kubeconfig")
    )

    if in_cluster:
        monkeypatch.setenv("KUBERNETES_SERVICE_HOST", "10.96.0.1")
    else:
        monkeypatch.delenv("KUBERNETES_SERVICE_HOST", raising=False)

    kubernetes_service.load_kubernetes_config(k8s.Configuration())

    assert calls == [expected]


def test_version_api_uses_shared_client(monkeypatch):
    kubernetes_service.get_api_client.cache_clear()
    monkeypatch.setattr(kubernetes_service, "load_kubernetes_config", lambda c: None)

    try:
        version_api = kubernetes_service.get_version_api()
        core_api = kubernetes_service.get_core_v1_api()

        assert version_api.api_client is core_api.api_client
    finally:
        kubernetes_service.get_api_client.cache_clear()
