from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from kubernetes.client.exceptions import ApiException

from app.main import app
from app.api.routes import metrics

client = TestClient(app)

PODS_URL = "/api/v1/cluster/metrics/pods"
NODES_URL = "/api/v1/cluster/metrics/nodes"

# Shapes below are what metrics-server really returns (plain dicts)


def pod_item(name, namespace="kubeops", containers=None):
    return {
        "metadata": {"name": name, "namespace": namespace},
        "timestamp": "2026-12-13T10:00:00Z",
        "window": "15.008s",
        "containers": containers if containers is not None else [
            {"name": "app", "usage": {"cpu": "12345678n", "memory": "82Mi"}}
        ],
    }


def node_item(name, cpu="350m", memory="2Gi"):
    return {
        "metadata": {"name": name},
        "timestamp": "2026-12-13T10:00:00Z",
        "window": "20.04s",
        "usage": {"cpu": cpu, "memory": memory},
    }


def make_node(name, cpu="4", memory="8Gi"):
    allocatable = None if cpu is None else {"cpu": cpu, "memory": memory}

    return SimpleNamespace(
        metadata=SimpleNamespace(name=name),
        status=SimpleNamespace(allocatable=allocatable)
    )


@pytest.fixture
def custom_api(monkeypatch):
    api = MagicMock()
    api.list_cluster_custom_object.return_value = {"items": []}
    api.list_namespaced_custom_object.return_value = {"items": []}
    monkeypatch.setattr(metrics, "get_custom_objects_api", lambda: api)

    return api


@pytest.fixture
def core_api(monkeypatch):
    api = MagicMock()
    api.list_node.return_value = SimpleNamespace(items=[])
    monkeypatch.setattr(metrics, "get_core_v1_api", lambda: api)

    return api


# Quantity conversion

@pytest.mark.parametrize("quantity, millicores", [
    ("250m", 250),
    ("2", 2000),
    ("1.5", 1500),
    ("123456789n", 123),
    ("1700u", 2),
    (None, 0),
])
def test_to_millicores(quantity, millicores):
    assert metrics.to_millicores(quantity) == millicores


@pytest.mark.parametrize("quantity, size", [
    ("512Mi", 536870912),
    ("2Gi", 2147483648),
    ("1000Ki", 1024000),
    ("1G", 1000000000),
    ("4096", 4096),
    (None, 0),
])
def test_to_bytes(quantity, size):
    assert metrics.to_bytes(quantity) == size


def test_to_percent():
    assert metrics.to_percent(350, 4000) == 8.8
    assert metrics.to_percent(1, 3) == 33.3
    assert metrics.to_percent(100, None) is None
    assert metrics.to_percent(100, 0) is None


# Pod metrics

def test_pod_metrics(custom_api):
    custom_api.list_cluster_custom_object.return_value = {"items": [
        pod_item("web", containers=[
            {"name": "app", "usage": {"cpu": "250m", "memory": "100Mi"}},
            {"name": "sidecar", "usage": {"cpu": "5m", "memory": "20Mi"}},
        ])
    ]}

    response = client.get(PODS_URL)

    assert response.status_code == 200
    assert response.json() == [
        {
            "name": "web",
            "namespace": "kubeops",
            "cpu_millicores": 255,
            "memory_bytes": 125829120,
            "containers": [
                {"name": "app", "cpu_millicores": 250, "memory_bytes": 104857600},
                {"name": "sidecar", "cpu_millicores": 5, "memory_bytes": 20971520},
            ],
            "timestamp": "2026-12-13T10:00:00Z",
            "window": "15.008s"
        }
    ]
    custom_api.list_cluster_custom_object.assert_called_once_with(
        "metrics.k8s.io", "v1beta1", "pods"
    )


def test_pod_metrics_sorted_by_namespace_and_name(custom_api):
    custom_api.list_cluster_custom_object.return_value = {"items": [
        pod_item("b", namespace="kubeops"),
        pod_item("z", namespace="default"),
        pod_item("a", namespace="kubeops"),
    ]}

    data = client.get(PODS_URL).json()

    assert [(p["namespace"], p["name"]) for p in data] == [
        ("default", "z"), ("kubeops", "a"), ("kubeops", "b")
    ]


def test_pod_metrics_namespace_filter(custom_api):
    response = client.get(PODS_URL, params={"namespace": "kubeops"})

    assert response.status_code == 200
    custom_api.list_namespaced_custom_object.assert_called_once_with(
        "metrics.k8s.io", "v1beta1", "kubeops", "pods"
    )
    custom_api.list_cluster_custom_object.assert_not_called()


def test_pod_without_containers_or_usage(custom_api):
    custom_api.list_cluster_custom_object.return_value = {"items": [
        pod_item("starting", containers=[]),
        pod_item("partial", containers=[{"name": "app"}]),
    ]}

    data = {p["name"]: p for p in client.get(PODS_URL).json()}

    assert data["starting"]["cpu_millicores"] == 0
    assert data["starting"]["containers"] == []
    assert data["partial"]["containers"][0]["memory_bytes"] == 0


def test_pod_metrics_invalid_namespace(custom_api):
    response = client.get(PODS_URL, params={"namespace": "Bad_Name"})

    assert response.status_code == 422
    custom_api.list_namespaced_custom_object.assert_not_called()


# Node metrics

def test_node_metrics_with_percentages(custom_api, core_api):
    custom_api.list_cluster_custom_object.return_value = {"items": [
        node_item("worker-01", cpu="350m", memory="2Gi")
    ]}
    core_api.list_node.return_value = SimpleNamespace(items=[
        make_node("worker-01", cpu="4", memory="8Gi")
    ])

    response = client.get(NODES_URL)

    assert response.status_code == 200
    assert response.json() == [
        {
            "name": "worker-01",
            "cpu_millicores": 350,
            "memory_bytes": 2147483648,
            "cpu_allocatable_millicores": 4000,
            "memory_allocatable_bytes": 8589934592,
            "cpu_percent": 8.8,
            "memory_percent": 25.0,
            "timestamp": "2026-12-13T10:00:00Z",
            "window": "20.04s"
        }
    ]
    custom_api.list_cluster_custom_object.assert_called_once_with(
        "metrics.k8s.io", "v1beta1", "nodes"
    )


def test_node_without_allocatable_has_no_percent(custom_api, core_api):
    # e.g. the Node was just removed, or reports no allocatable yet
    custom_api.list_cluster_custom_object.return_value = {"items": [
        node_item("worker-01"),
        node_item("worker-02"),
    ]}
    core_api.list_node.return_value = SimpleNamespace(items=[
        make_node("worker-02", cpu=None)
    ])

    data = client.get(NODES_URL).json()

    for node in data:
        assert node["cpu_millicores"] == 350
        assert node["cpu_allocatable_millicores"] is None
        assert node["cpu_percent"] is None
        assert node["memory_percent"] is None


def test_node_metrics_sorted_by_name(custom_api, core_api):
    custom_api.list_cluster_custom_object.return_value = {"items": [
        node_item("worker-02"), node_item("control-plane"), node_item("worker-01")
    ]}

    names = [n["name"] for n in client.get(NODES_URL).json()]

    assert names == ["control-plane", "worker-01", "worker-02"]


# metrics-server problems

@pytest.mark.parametrize("url", [PODS_URL, NODES_URL])
@pytest.mark.parametrize("status", [404, 503])
def test_metrics_server_missing_returns_503(custom_api, core_api, url, status):
    custom_api.list_cluster_custom_object.side_effect = ApiException(
        status=status,
        reason="Not Found" if status == 404 else "Service Unavailable"
    )

    response = client.get(url)

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Metrics API is not available. Is metrics-server installed and running?"
    }


@pytest.mark.parametrize("url", [PODS_URL, NODES_URL])
def test_metrics_forbidden(custom_api, core_api, url):
    custom_api.list_cluster_custom_object.side_effect = ApiException(
        status=403,
        reason="Forbidden"
    )

    response = client.get(url)

    assert response.status_code == 403
    assert response.json() == {
        "detail": "You don't have permission to access metrics"
    }


def test_metrics_other_api_error(custom_api):
    custom_api.list_cluster_custom_object.side_effect = ApiException(
        status=500,
        reason="Internal Server Error"
    )

    response = client.get(PODS_URL)

    assert response.status_code == 500


def test_custom_objects_api_uses_shared_client(monkeypatch):
    from app.services import kubernetes_service

    kubernetes_service.get_api_client.cache_clear()
    monkeypatch.setattr(kubernetes_service, "load_kubernetes_config", lambda c: None)

    try:
        custom = kubernetes_service.get_custom_objects_api()
        core = kubernetes_service.get_core_v1_api()

        assert custom.api_client is core.api_client
    finally:
        kubernetes_service.get_api_client.cache_clear()


@pytest.mark.parametrize("url", [PODS_URL, NODES_URL])
def test_openapi_documents_metrics_503(url):
    responses = client.get("/openapi.json").json()["paths"][url]["get"]["responses"]

    assert "503" in responses
    assert "metrics-server" in responses["503"]["description"]
    example = responses["503"]["content"]["application/json"]["example"]
    assert example == {
        "detail": "Metrics API is not available. Is metrics-server installed and running?"
    }
