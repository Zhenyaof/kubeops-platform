from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException

from app.main import app
from app.api.routes import pods

client = TestClient(app)


def make_pod(name, container_statuses, containers=1):
    return SimpleNamespace(
        metadata=SimpleNamespace(
            name=name,
            namespace="default"
        ),
        spec=SimpleNamespace(
            node_name="worker-01",
            containers=[SimpleNamespace() for _ in range(containers)]
        ),
        status=SimpleNamespace(
            phase="Running",
            pod_ip="10.244.0.5",
            container_statuses=container_statuses
        )
    )


def mock_api_with(monkeypatch, items):
    mock_api = MagicMock()
    mock_api.list_pod_for_all_namespaces.return_value = SimpleNamespace(
        items=items
    )

    monkeypatch.setattr(
        pods,
        "get_core_v1_api",
        lambda: mock_api
    )

    return mock_api


def test_pods_without_kubernetes_config(monkeypatch):
    def mock_get_core_v1_api():
        raise ConfigException("Kubernetes config not found")

    monkeypatch.setattr(
        pods,
        "get_core_v1_api",
        mock_get_core_v1_api
    )

    response = client.get("/api/v1/cluster/pods")

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Kubernetes configuration is missing or invalid"
    }


def test_get_pods_success(monkeypatch):
    pod = make_pod(
        "web",
        container_statuses=[
            SimpleNamespace(ready=True, restart_count=2),
            SimpleNamespace(ready=False, restart_count=1)
        ],
        containers=2
    )
    mock_api_with(monkeypatch, [pod])

    response = client.get("/api/v1/cluster/pods")

    assert response.status_code == 200
    assert response.json() == [
        {
            "name": "web",
            "namespace": "default",
            "status": "Running",
            "node": "worker-01",
            "pod_ip": "10.244.0.5",
            "ready_containers": 1,
            "total_containers": 2,
            "restart_count": 3
        }
    ]


def test_get_pods_without_container_statuses(monkeypatch):
    # A Pending pod has no container statuses yet
    pod = make_pod("pending", container_statuses=None)
    mock_api_with(monkeypatch, [pod])

    response = client.get("/api/v1/cluster/pods")

    assert response.status_code == 200

    data = response.json()[0]

    assert data["ready_containers"] == 0
    assert data["total_containers"] == 1
    assert data["restart_count"] == 0


def test_get_pods_empty(monkeypatch):
    mock_api_with(monkeypatch, [])

    response = client.get("/api/v1/cluster/pods")

    assert response.status_code == 200
    assert response.json() == []


def test_pods_forbidden(monkeypatch):
    mock_api = mock_api_with(monkeypatch, [])
    mock_api.list_pod_for_all_namespaces.side_effect = ApiException(
        status=403,
        reason="Forbidden"
    )

    response = client.get("/api/v1/cluster/pods")

    assert response.status_code == 403
    assert response.json()["detail"] == "You don't have permission to access pods"


def test_pods_api_error(monkeypatch):
    mock_api = mock_api_with(monkeypatch, [])
    mock_api.list_pod_for_all_namespaces.side_effect = ApiException(
        status=500,
        reason="Internal Server Error"
    )

    response = client.get("/api/v1/cluster/pods")

    assert response.status_code == 500
    assert response.json()["detail"] == "Kubernetes API error"
