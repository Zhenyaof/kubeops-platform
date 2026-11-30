import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from kubernetes.client.exceptions import ApiException

from app.main import app
from app.api.routes import pod_logs

client = TestClient(app)

URL = "/api/v1/cluster/pods/default/web-7d9f/logs"


def make_pod(containers=("app",), init_containers=()):
    return SimpleNamespace(
        spec=SimpleNamespace(
            containers=[SimpleNamespace(name=name) for name in containers],
            init_containers=[SimpleNamespace(name=name) for name in init_containers]
        )
    )


def mock_api_with(monkeypatch, pod, logs="line 1\nline 2\n"):
    mock_api = MagicMock()
    mock_api.read_namespaced_pod.return_value = pod
    mock_api.read_namespaced_pod_log.return_value = logs

    monkeypatch.setattr(
        pod_logs,
        "get_core_v1_api",
        lambda: mock_api
    )

    return mock_api


def test_get_logs_single_container(monkeypatch):
    mock_api = mock_api_with(monkeypatch, make_pod())

    response = client.get(URL)

    assert response.status_code == 200
    assert response.json() == {
        "pod": "web-7d9f",
        "namespace": "default",
        "container": "app",
        "previous": False,
        "tail_lines": 100,
        "logs": "line 1\nline 2\n"
    }
    mock_api.read_namespaced_pod_log.assert_called_once_with(
        "web-7d9f",
        "default",
        container="app",
        tail_lines=100,
        previous=False,
        limit_bytes=pod_logs.MAX_LOG_BYTES
    )


def test_get_logs_with_options(monkeypatch):
    mock_api = mock_api_with(monkeypatch, make_pod(containers=("app", "sidecar")))

    response = client.get(
        URL,
        params={"container": "sidecar", "tail_lines": 20, "previous": "true"}
    )

    assert response.status_code == 200
    assert response.json()["container"] == "sidecar"
    assert response.json()["previous"] is True

    kwargs = mock_api.read_namespaced_pod_log.call_args.kwargs
    assert kwargs["container"] == "sidecar"
    assert kwargs["tail_lines"] == 20
    assert kwargs["previous"] is True


def test_init_container_logs(monkeypatch):
    mock_api_with(monkeypatch, make_pod(containers=("app",), init_containers=("migrate",)))

    response = client.get(URL, params={"container": "migrate"})

    assert response.status_code == 200
    assert response.json()["container"] == "migrate"


def test_empty_logs(monkeypatch):
    mock_api_with(monkeypatch, make_pod(), logs="")

    response = client.get(URL)

    assert response.status_code == 200
    assert response.json()["logs"] == ""


def test_multiple_containers_require_container_name(monkeypatch):
    mock_api = mock_api_with(monkeypatch, make_pod(containers=("app", "sidecar")))

    response = client.get(URL)

    assert response.status_code == 400
    assert "app, sidecar" in response.json()["detail"]
    mock_api.read_namespaced_pod_log.assert_not_called()


def test_unknown_container_returns_404(monkeypatch):
    mock_api = mock_api_with(monkeypatch, make_pod())

    response = client.get(URL, params={"container": "missing"})

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Container 'missing' not found in this Pod"
    }
    mock_api.read_namespaced_pod_log.assert_not_called()


def test_pod_not_found(monkeypatch):
    mock_api = mock_api_with(monkeypatch, None)
    mock_api.read_namespaced_pod.side_effect = ApiException(
        status=404,
        reason="Not Found"
    )

    response = client.get(URL)

    assert response.status_code == 404
    assert response.json() == {"detail": "Kubernetes resource not found"}


def test_no_previous_container_returns_400(monkeypatch):
    # Asking for the previous log of a container that never restarted
    mock_api = mock_api_with(monkeypatch, make_pod())
    error = ApiException(status=400, reason="Bad Request")
    error.body = json.dumps({
        "message": 'previous terminated container "app" in pod "web-7d9f" not found'
    })
    mock_api.read_namespaced_pod_log.side_effect = error

    response = client.get(URL, params={"previous": "true"})

    assert response.status_code == 400
    assert response.json() == {
        "detail": 'previous terminated container "app" in pod "web-7d9f" not found'
    }


def test_logs_forbidden(monkeypatch):
    mock_api = mock_api_with(monkeypatch, make_pod())
    mock_api.read_namespaced_pod_log.side_effect = ApiException(
        status=403,
        reason="Forbidden"
    )

    response = client.get(URL)

    assert response.status_code == 403
    assert response.json() == {
        "detail": "You don't have permission to access pod logs"
    }


@pytest.mark.parametrize("params", [
    {"tail_lines": 0},           # at least 1 line
    {"tail_lines": 5001},        # at most 5000 lines
    {"tail_lines": "ten"},       # must be a number
    {"container": "App"},        # uppercase is not allowed
    {"container": "my_app"},     # underscore is not allowed
    {"previous": "maybe"},       # must be true or false
])
def test_invalid_parameters_return_422(monkeypatch, params):
    mock_api = mock_api_with(monkeypatch, make_pod())

    response = client.get(URL, params=params)

    assert response.status_code == 422
    mock_api.read_namespaced_pod.assert_not_called()


def test_invalid_pod_name_returns_422(monkeypatch):
    mock_api = mock_api_with(monkeypatch, make_pod())

    response = client.get("/api/v1/cluster/pods/default/Web_1/logs")

    assert response.status_code == 422
    mock_api.read_namespaced_pod.assert_not_called()
