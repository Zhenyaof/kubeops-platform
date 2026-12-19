from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from kubernetes.client.exceptions import ApiException

from app.main import app
from app.api.routes import metrics, nodes, pods
from app.core import config

client = TestClient(app)


def failing_pods_api(monkeypatch, status, headers=None):
    error = ApiException(status=status, reason="error")
    error.headers = headers

    api = MagicMock()
    api.list_pod_for_all_namespaces.side_effect = error
    monkeypatch.setattr(pods, "get_core_v1_api", lambda: api)


# Kubernetes API answers that used to become a generic 500

def test_throttled_by_kubernetes_returns_503_with_retry_after(monkeypatch):
    failing_pods_api(monkeypatch, 429, headers={"Retry-After": "5"})

    response = client.get("/api/v1/cluster/pods")

    assert response.status_code == 503
    assert response.json() == {"detail": "Kubernetes API is busy, try again later"}
    assert response.headers["Retry-After"] == "5"


@pytest.mark.parametrize("headers", [None, {}, {"Retry-After": "soon"}])
def test_throttled_without_usable_retry_after_defaults_to_1(monkeypatch, headers):
    failing_pods_api(monkeypatch, 429, headers=headers)

    response = client.get("/api/v1/cluster/pods")

    assert response.status_code == 503
    assert response.headers["Retry-After"] == "1"


def test_rejected_credentials_return_503(monkeypatch):
    failing_pods_api(monkeypatch, 401)

    response = client.get("/api/v1/cluster/pods")

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Backend could not authenticate to the Kubernetes API"
    }


# Incomplete objects must not break a whole list

def test_node_without_node_info(monkeypatch):
    new_node = SimpleNamespace(
        metadata=SimpleNamespace(name="worker-new", labels=None),
        status=SimpleNamespace(conditions=None, addresses=None, node_info=None)
    )
    api = MagicMock()
    api.list_node.return_value = SimpleNamespace(items=[new_node], metadata=None)
    monkeypatch.setattr(nodes, "get_core_v1_api", lambda: api)

    response = client.get("/api/v1/cluster/nodes")

    assert response.status_code == 200
    assert response.json()[0]["kubelet_version"] is None


def test_pod_metrics_with_null_usage_and_metadata(monkeypatch):
    api = MagicMock()
    api.list_cluster_custom_object.return_value = {"items": [
        {
            "metadata": {"name": "web", "namespace": "kubeops"},
            "containers": [{"name": "app", "usage": None}]
        },
        {"metadata": None, "containers": None},
    ]}
    monkeypatch.setattr(metrics, "get_custom_objects_api", lambda: api)

    response = client.get("/api/v1/cluster/metrics/pods")

    assert response.status_code == 200
    data = {pod["name"]: pod for pod in response.json()}
    assert data["web"]["containers"][0]["cpu_millicores"] == 0
    assert data[""]["containers"] == []


def test_node_metrics_with_null_usage_and_status(monkeypatch):
    custom = MagicMock()
    custom.list_cluster_custom_object.return_value = {"items": [
        {"metadata": {"name": "worker-01"}, "usage": None},
    ]}
    core = MagicMock()
    core.list_node.return_value = SimpleNamespace(items=[
        SimpleNamespace(metadata=SimpleNamespace(name="worker-01"), status=None)
    ])
    monkeypatch.setattr(metrics, "get_custom_objects_api", lambda: custom)
    monkeypatch.setattr(metrics, "get_core_v1_api", lambda: core)

    response = client.get("/api/v1/cluster/metrics/nodes")

    assert response.status_code == 200
    [node] = response.json()
    assert node["cpu_millicores"] == 0
    assert node["cpu_percent"] is None


# Compatibility and version

def test_compatibility_constants_match_settings():
    # Older code imports these names, so they must stay and stay in sync
    assert config.PROJECT_NAME == config.settings.project_name
    assert config.PROJECT_DESCRIPTION == config.settings.project_description
    assert config.VERSION == config.settings.version == "1.0.1"


def test_version_is_1_0_1():
    assert client.get("/openapi.json").json()["info"]["version"] == "1.0.1"
