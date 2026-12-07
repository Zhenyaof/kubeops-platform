from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import MaxRetryError

from app.main import app
from app.api.routes import health

client = TestClient(app)


def test_ready_when_kubernetes_is_reachable(monkeypatch):
    mock_api = MagicMock()
    mock_api.get_code.return_value = SimpleNamespace(git_version="v1.31.2")
    monkeypatch.setattr(health, "get_version_api", lambda: mock_api)

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "kubernetes_version": "v1.31.2"
    }
    # Uses the short readiness timeout, not the normal request timeout
    mock_api.get_code.assert_called_once_with(_request_timeout=3)


@pytest.mark.parametrize("error", [
    ConfigException("kubeconfig not found"),
    MaxRetryError(pool=None, url="/version"),
    ApiException(status=500, reason="Internal Server Error"),
])
def test_not_ready_when_kubernetes_fails(monkeypatch, error):
    mock_api = MagicMock()
    mock_api.get_code.side_effect = error
    monkeypatch.setattr(health, "get_version_api", lambda: mock_api)

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not ready",
        "detail": "Kubernetes API is not reachable"
    }


def test_not_ready_when_config_cannot_load(monkeypatch):
    def broken_version_api():
        raise ConfigException("kubeconfig not found")

    monkeypatch.setattr(health, "get_version_api", broken_version_api)

    response = client.get("/ready")

    assert response.status_code == 503


def test_health_does_not_call_kubernetes(monkeypatch):
    def fail():
        raise AssertionError("/health must not call Kubernetes")

    monkeypatch.setattr(health, "get_version_api", fail)

    response = client.get("/health")

    assert response.status_code == 200
