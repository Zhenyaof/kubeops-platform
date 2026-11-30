from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException

from app.main import app
from app.api.routes import namespaces

client = TestClient(app)


def make_namespace(name, phase="Active"):
    return SimpleNamespace(
        metadata=SimpleNamespace(
            name=name,
            creation_timestamp=datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)
        ),
        status=SimpleNamespace(phase=phase)
    )


def mock_api_with(monkeypatch, items):
    mock_api = MagicMock()
    mock_api.list_namespace.return_value = SimpleNamespace(items=items)

    monkeypatch.setattr(
        namespaces,
        "get_core_v1_api",
        lambda: mock_api
    )

    return mock_api


def test_get_namespaces_success(monkeypatch):
    mock_api_with(monkeypatch, [
        make_namespace("default"),
        make_namespace("old-team", phase="Terminating")
    ])

    response = client.get("/api/v1/cluster/namespaces")

    assert response.status_code == 200
    assert response.json() == [
        {
            "name": "default",
            "status": "Active",
            "created_at": "2026-11-01T12:00:00Z"
        },
        {
            "name": "old-team",
            "status": "Terminating",
            "created_at": "2026-11-01T12:00:00Z"
        }
    ]


def test_get_namespaces_empty(monkeypatch):
    mock_api_with(monkeypatch, [])

    response = client.get("/api/v1/cluster/namespaces")

    assert response.status_code == 200
    assert response.json() == []


def test_namespaces_without_kubernetes_config(monkeypatch):
    def mock_get_core_v1_api():
        raise ConfigException("Kubernetes config not found")

    monkeypatch.setattr(
        namespaces,
        "get_core_v1_api",
        mock_get_core_v1_api
    )

    response = client.get("/api/v1/cluster/namespaces")

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Kubernetes configuration is missing or invalid"
    }


def test_namespaces_forbidden(monkeypatch):
    mock_api = mock_api_with(monkeypatch, [])
    mock_api.list_namespace.side_effect = ApiException(
        status=403,
        reason="Forbidden"
    )

    response = client.get("/api/v1/cluster/namespaces")

    assert response.status_code == 403
    assert response.json()["detail"] == "You don't have permission to access namespaces"


def test_namespaces_api_error(monkeypatch):
    mock_api = mock_api_with(monkeypatch, [])
    mock_api.list_namespace.side_effect = ApiException(
        status=500,
        reason="Internal Server Error"
    )

    response = client.get("/api/v1/cluster/namespaces")

    assert response.status_code == 500
    assert response.json()["detail"] == "Kubernetes API error"
