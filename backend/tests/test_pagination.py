import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from kubernetes import client as k8s
from kubernetes.client.exceptions import ApiException

from app.main import app
from app.api.routes import deployments, namespaces, nodes, pods, services

client = TestClient(app)

# (route module, API getter, URL, list method used without a namespace)
ENDPOINTS = [
    (pods, "get_core_v1_api", "/api/v1/cluster/pods", "list_pod_for_all_namespaces"),
    (services, "get_core_v1_api", "/api/v1/cluster/services", "list_service_for_all_namespaces"),
    (deployments, "get_apps_v1_api", "/api/v1/cluster/deployments", "list_deployment_for_all_namespaces"),
    (nodes, "get_core_v1_api", "/api/v1/cluster/nodes", "list_node"),
    (namespaces, "get_core_v1_api", "/api/v1/cluster/namespaces", "list_namespace"),
]


def page(token=None):
    # An empty list page, with a continue token when more pages exist
    return SimpleNamespace(
        items=[],
        metadata=SimpleNamespace(_continue=token)
    )


def mock_api(monkeypatch, module, getter, method, result):
    api = MagicMock()
    getattr(api, method).return_value = result
    monkeypatch.setattr(module, getter, lambda: api)

    return getattr(api, method)


@pytest.mark.parametrize("module, getter, url, method", ENDPOINTS)
def test_first_page(monkeypatch, module, getter, url, method):
    list_method = mock_api(monkeypatch, module, getter, method, page("token-2"))

    response = client.get(url, params={"limit": 50})

    assert response.status_code == 200
    assert response.json() == []
    assert response.headers["X-Continue-Token"] == "token-2"
    list_method.assert_called_once_with(limit=50)


@pytest.mark.parametrize("module, getter, url, method", ENDPOINTS)
def test_next_page(monkeypatch, module, getter, url, method):
    list_method = mock_api(monkeypatch, module, getter, method, page("token-3"))

    response = client.get(url, params={"limit": 50, "continue": "token-2"})

    assert response.status_code == 200
    list_method.assert_called_once_with(limit=50, _continue="token-2")


@pytest.mark.parametrize("module, getter, url, method", ENDPOINTS)
def test_last_page_has_no_token(monkeypatch, module, getter, url, method):
    mock_api(monkeypatch, module, getter, method, page(None))

    response = client.get(url, params={"limit": 50, "continue": "token-9"})

    assert response.status_code == 200
    assert "X-Continue-Token" not in response.headers


@pytest.mark.parametrize("module, getter, url, method", ENDPOINTS)
def test_without_pagination_nothing_changes(monkeypatch, module, getter, url, method):
    list_method = mock_api(monkeypatch, module, getter, method, page(None))

    response = client.get(url)

    assert response.status_code == 200
    list_method.assert_called_once_with()


def test_pagination_with_namespace_filter(monkeypatch):
    api = MagicMock()
    api.list_namespaced_pod.return_value = page("next")
    monkeypatch.setattr(pods, "get_core_v1_api", lambda: api)

    response = client.get(
        "/api/v1/cluster/pods",
        params={"namespace": "kubeops", "limit": 10}
    )

    assert response.headers["X-Continue-Token"] == "next"
    api.list_namespaced_pod.assert_called_once_with("kubeops", limit=10)


def test_token_from_real_kubernetes_list(monkeypatch):
    # The real client stores the token as metadata._continue
    result = k8s.V1NamespaceList(
        items=[],
        metadata=k8s.V1ListMeta(**{"_continue": "real-token"})
    )
    mock_api(monkeypatch, namespaces, "get_core_v1_api", "list_namespace", result)

    response = client.get("/api/v1/cluster/namespaces", params={"limit": 1})

    assert response.headers["X-Continue-Token"] == "real-token"


def test_expired_token_returns_410(monkeypatch):
    error = ApiException(status=410, reason="Gone")
    error.body = json.dumps({
        "message": "The provided continue parameter is too old to display a consistent list result."
    })
    list_method = mock_api(monkeypatch, pods, "get_core_v1_api", "list_pod_for_all_namespaces", None)
    list_method.side_effect = error

    response = client.get("/api/v1/cluster/pods", params={"continue": "old-token"})

    assert response.status_code == 410
    assert "too old" in response.json()["detail"]


@pytest.mark.parametrize("params", [
    {"limit": 0},
    {"limit": 1001},
    {"limit": "many"},
    {"continue": ""},
    {"continue": "a" * 4097},
])
def test_invalid_pagination_returns_422(monkeypatch, params):
    list_method = mock_api(monkeypatch, pods, "get_core_v1_api", "list_pod_for_all_namespaces", page())

    response = client.get("/api/v1/cluster/pods", params=params)

    assert response.status_code == 422
    list_method.assert_not_called()


@pytest.mark.parametrize("token", [
    "token with spaces",
    "a:b;c,d!e@f#g$h%i^j&k*l(m)n",
    "tilde~quote'double\"pipe|",
    "ünïcödé-tøken",
])
def test_continue_token_is_passed_through_unchanged(monkeypatch, token):
    # Tokens are opaque, so any characters must reach Kubernetes as they are
    list_method = mock_api(monkeypatch, pods, "get_core_v1_api", "list_pod_for_all_namespaces", page())

    response = client.get("/api/v1/cluster/pods", params={"continue": token})

    assert response.status_code == 200
    list_method.assert_called_once_with(_continue=token)
