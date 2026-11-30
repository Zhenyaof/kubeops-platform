from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import deployments, pods, services

client = TestClient(app)

# (route module, API getter, URL, namespaced method, all-namespaces method)
ENDPOINTS = [
    (
        pods,
        "get_core_v1_api",
        "/api/v1/cluster/pods",
        "list_namespaced_pod",
        "list_pod_for_all_namespaces"
    ),
    (
        services,
        "get_core_v1_api",
        "/api/v1/cluster/services",
        "list_namespaced_service",
        "list_service_for_all_namespaces"
    ),
    (
        deployments,
        "get_apps_v1_api",
        "/api/v1/cluster/deployments",
        "list_namespaced_deployment",
        "list_deployment_for_all_namespaces"
    ),
]


def mock_empty_api(monkeypatch, module, getter):
    mock_api = MagicMock()
    mock_api.configure_mock(**{
        "list_namespaced_pod.return_value": SimpleNamespace(items=[]),
        "list_namespaced_service.return_value": SimpleNamespace(items=[]),
        "list_namespaced_deployment.return_value": SimpleNamespace(items=[]),
        "list_pod_for_all_namespaces.return_value": SimpleNamespace(items=[]),
        "list_service_for_all_namespaces.return_value": SimpleNamespace(items=[]),
        "list_deployment_for_all_namespaces.return_value": SimpleNamespace(items=[]),
    })

    monkeypatch.setattr(module, getter, lambda: mock_api)

    return mock_api


@pytest.mark.parametrize("module, getter, url, namespaced, all_namespaces", ENDPOINTS)
def test_filter_by_namespace(monkeypatch, module, getter, url, namespaced, all_namespaces):
    mock_api = mock_empty_api(monkeypatch, module, getter)

    response = client.get(url, params={"namespace": "kube-system"})

    assert response.status_code == 200
    getattr(mock_api, namespaced).assert_called_once_with("kube-system")
    getattr(mock_api, all_namespaces).assert_not_called()


@pytest.mark.parametrize("module, getter, url, namespaced, all_namespaces", ENDPOINTS)
def test_without_namespace_lists_all(monkeypatch, module, getter, url, namespaced, all_namespaces):
    mock_api = mock_empty_api(monkeypatch, module, getter)

    response = client.get(url)

    assert response.status_code == 200
    getattr(mock_api, all_namespaces).assert_called_once_with()
    getattr(mock_api, namespaced).assert_not_called()


@pytest.mark.parametrize("module, getter, url, namespaced, all_namespaces", ENDPOINTS)
@pytest.mark.parametrize("bad_namespace", [
    "Default",          # uppercase is not allowed
    "my_namespace",     # underscore is not allowed
    "-default",         # must start with a letter or number
    "default-",         # must end with a letter or number
    "a" * 64,           # longer than 63 characters
    "",                 # empty value
])
def test_invalid_namespace_returns_422(monkeypatch, module, getter, url, namespaced, all_namespaces, bad_namespace):
    mock_api = mock_empty_api(monkeypatch, module, getter)

    response = client.get(url, params={"namespace": bad_namespace})

    assert response.status_code == 422
    getattr(mock_api, namespaced).assert_not_called()
    getattr(mock_api, all_namespaces).assert_not_called()
