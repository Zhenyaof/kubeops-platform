import socket
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from kubernetes import client as k8s
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import MaxRetryError, NewConnectionError, ReadTimeoutError
from urllib3.util.retry import Retry

from app.main import app
from app.api.routes import namespaces, pods
from app.core.config import Settings
from app.services import kubernetes_service

client = TestClient(app)
# Unexpected errors are re-raised by the test client unless this is off
safe_client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def fresh_api_client():
    kubernetes_service.get_api_client.cache_clear()
    yield
    kubernetes_service.get_api_client.cache_clear()


# Settings

def test_settings_defaults():
    settings = Settings()

    assert settings.kubernetes_connect_timeout == 5
    assert settings.kubernetes_read_timeout == 20
    assert settings.auth_enabled is False


def test_settings_from_environment(monkeypatch):
    monkeypatch.setenv("KUBEOPS_KUBERNETES_READ_TIMEOUT", "7.5")
    monkeypatch.setenv("KUBEOPS_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("KUBEOPS_CORS_ORIGINS", "https://a.example, https://b.example")

    settings = Settings()

    assert settings.kubernetes_read_timeout == 7.5
    assert settings.log_level == "DEBUG"
    assert settings.cors_origin_list == ["https://a.example", "https://b.example"]


@pytest.mark.parametrize("name, value", [
    ("KUBEOPS_KUBERNETES_READ_TIMEOUT", "0"),
    ("KUBEOPS_KUBERNETES_RETRIES", "-1"),
    ("KUBEOPS_LOG_LEVEL", "LOUD"),
])
def test_invalid_settings_are_rejected(monkeypatch, name, value):
    monkeypatch.setenv(name, value)

    with pytest.raises(ValueError):
        Settings()


# Kubernetes client

def test_config_is_loaded_once(monkeypatch, fresh_api_client):
    calls = []
    monkeypatch.setattr(
        kubernetes_service,
        "load_kubernetes_config",
        lambda configuration: calls.append(configuration)
    )

    core = kubernetes_service.get_core_v1_api()
    apps = kubernetes_service.get_apps_v1_api()
    kubernetes_service.get_core_v1_api()

    assert len(calls) == 1
    assert core.api_client is apps.api_client


def test_failed_config_load_is_retried(monkeypatch, fresh_api_client):
    attempts = []

    def flaky_load(configuration):
        attempts.append(configuration)
        if len(attempts) == 1:
            raise ConfigException("kubeconfig not mounted yet")

    monkeypatch.setattr(kubernetes_service, "load_kubernetes_config", flaky_load)

    with pytest.raises(ConfigException):
        kubernetes_service.get_api_client()

    assert kubernetes_service.get_api_client() is not None
    assert len(attempts) == 2


def test_client_uses_timeouts_and_retries_from_settings(monkeypatch, fresh_api_client):
    monkeypatch.setattr(kubernetes_service, "load_kubernetes_config", lambda c: None)

    api_client = kubernetes_service.get_api_client()

    assert api_client.default_timeout == (5, 20)
    assert api_client.configuration.retries.total == 1


def test_default_timeout_is_added_to_requests(monkeypatch):
    seen = []
    monkeypatch.setattr(
        k8s.ApiClient,
        "call_api",
        lambda self, *args, **kwargs: seen.append(kwargs["_request_timeout"])
    )
    api_client = kubernetes_service.TimeoutApiClient(
        k8s.Configuration(),
        default_timeout=(5, 20)
    )

    api_client.call_api("GET", "https://example/api")
    api_client.call_api("GET", "https://example/api", _request_timeout=3)

    assert seen == [(5, 20), 3]


def make_real_client(port):
    configuration = k8s.Configuration()
    configuration.host = f"http://127.0.0.1:{port}"
    configuration.retries = Retry(total=0)
    # Ignore any proxy from the environment for this local test server
    configuration.proxy = None

    return kubernetes_service.TimeoutApiClient(
        configuration,
        default_timeout=(0.5, 0.5)
    )


def test_slow_kubernetes_api_returns_504(monkeypatch):
    # A server that accepts connections but never answers
    server = socket.create_server(("127.0.0.1", 0))
    connections = []

    def accept_forever():
        while True:
            try:
                connections.append(server.accept()[0])
            except OSError:
                return

    threading.Thread(target=accept_forever, daemon=True).start()
    port = server.getsockname()[1]

    api = k8s.CoreV1Api(make_real_client(port))
    monkeypatch.setattr(namespaces, "get_core_v1_api", lambda: api)

    try:
        response = client.get("/api/v1/cluster/namespaces")
    finally:
        server.close()
        for connection in connections:
            connection.close()

    assert response.status_code == 504
    assert response.json() == {"detail": "Kubernetes API request timed out"}


def test_refused_connection_returns_503(monkeypatch):
    mock_api = MagicMock()
    mock_api.list_namespace.side_effect = MaxRetryError(
        pool=None,
        url="/api/v1/namespaces",
        reason=NewConnectionError(None, "Connection refused")
    )
    monkeypatch.setattr(namespaces, "get_core_v1_api", lambda: mock_api)

    response = client.get("/api/v1/cluster/namespaces")

    assert response.status_code == 503
    assert response.json() == {"detail": "Kubernetes cluster is unavailable"}


def test_timeout_after_retries_returns_504(monkeypatch):
    mock_api = MagicMock()
    mock_api.list_pod_for_all_namespaces.side_effect = MaxRetryError(
        pool=None,
        url="/api/v1/pods",
        reason=ReadTimeoutError(pool=None, url="/api/v1/pods", message="timed out")
    )
    monkeypatch.setattr(pods, "get_core_v1_api", lambda: mock_api)

    response = client.get("/api/v1/cluster/pods")

    assert response.status_code == 504


def test_unexpected_error_returns_json_500(monkeypatch):
    # e.g. Kubernetes returns an object without the expected fields
    mock_api = MagicMock()
    mock_api.list_namespace.return_value = SimpleNamespace(
        items=[SimpleNamespace(metadata=None, status=None)]
    )
    monkeypatch.setattr(namespaces, "get_core_v1_api", lambda: mock_api)

    response = safe_client.get("/api/v1/cluster/namespaces")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
