from fastapi.testclient import TestClient
from app.main import app
from app.api.routes import services
from types import SimpleNamespace
from unittest.mock import MagicMock
from kubernetes.client.exceptions import ApiException

client = TestClient(app)


def test_services_without_kubernetes_config(monkeypatch):
    def mock_get_core_v1_api():
        from kubernetes.config.config_exception import ConfigException
        raise ConfigException("Kubernetes config not found")

    monkeypatch.setattr(
        services,
        "get_core_v1_api",
        mock_get_core_v1_api
    )

    response = client.get("/api/v1/cluster/services")

    assert response.status_code == 503
    assert response.json()["detail"] == "Kubernetes configuration is missing or invalid"

def test_get_services_success(monkeypatch):
    mock_service = SimpleNamespace(
        metadata=SimpleNamespace(
            name="nginx",
            namespace="default"
        ),
        spec=SimpleNamespace(
            type="ClusterIP",
            cluster_ip="10.96.0.10",
            ports=[
                SimpleNamespace(port=80),
                SimpleNamespace(port=443)
            ]
        )
    )

    mock_api = MagicMock()
    mock_api.list_service_for_all_namespaces.return_value = SimpleNamespace(
        items=[mock_service]
    )

    monkeypatch.setattr(
        services,
        "get_core_v1_api",
        lambda: mock_api
    )

    response = client.get("/api/v1/cluster/services")

    assert response.status_code == 200
    assert response.json() == [
        {
            "name": "nginx",
            "namespace": "default",
            "type": "ClusterIP",
            "cluster_ip": "10.96.0.10",
            "external_ip": None,
            "ports": [80, 443]
        }
    ]

def test_get_services_empty(monkeypatch):
    mock_api = MagicMock()
    mock_api.list_service_for_all_namespaces.return_value = SimpleNamespace(
        items=[]
    )

    monkeypatch.setattr(
        services,
        "get_core_v1_api",
        lambda: mock_api
    )

    response = client.get("/api/v1/cluster/services")

    assert response.status_code == 200
    assert response.json() == []

def test_services_forbidden(monkeypatch):
    mock_api = MagicMock()

    mock_api.list_service_for_all_namespaces.side_effect = ApiException(
        status=403,
        reason="Forbidden"
    )

    monkeypatch.setattr(
        services,
        "get_core_v1_api",
        lambda: mock_api
    )

    response = client.get("/api/v1/cluster/services")

    assert response.status_code == 403
    assert response.json()["detail"] == "You don't have permission to access services"

def test_services_api_error(monkeypatch):
    mock_api = MagicMock()

    mock_api.list_service_for_all_namespaces.side_effect = ApiException(
        status=500,
        reason="Internal Server Error"
    )

    monkeypatch.setattr(
        services,
        "get_core_v1_api",
        lambda: mock_api
    )

    response = client.get("/api/v1/cluster/services")

    assert response.status_code == 500
    assert response.json()["detail"] == "Kubernetes API error"