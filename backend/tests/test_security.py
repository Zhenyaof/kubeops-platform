from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import health, namespaces
from app.core.config import Settings, get_settings
from app.core.security import add_cors, is_valid_key

client = TestClient(app)

KEY = "a-long-test-key-0001"
OTHER_KEY = "a-long-test-key-0002"


@pytest.fixture
def auth_enabled():
    app.dependency_overrides[get_settings] = lambda: Settings(
        auth_enabled=True,
        api_keys=f"{KEY}, {OTHER_KEY}"
    )
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def cluster(monkeypatch):
    api = MagicMock()
    api.list_namespace.return_value = SimpleNamespace(items=[])
    monkeypatch.setattr(namespaces, "get_core_v1_api", lambda: api)

    version_api = MagicMock()
    version_api.get_code.return_value = SimpleNamespace(git_version="v1.31.2")
    monkeypatch.setattr(health, "get_version_api", lambda: version_api)


URL = "/api/v1/cluster/namespaces"


def test_auth_disabled_by_default(cluster):
    response = client.get(URL)

    assert response.status_code == 200


def test_missing_key_returns_401(auth_enabled, cluster):
    response = client.get(URL)

    assert response.status_code == 401
    assert response.json() == {"detail": "Missing or invalid API key"}
    assert response.headers["WWW-Authenticate"] == "ApiKey"


def test_wrong_key_returns_401(auth_enabled, cluster):
    response = client.get(URL, headers={"X-API-Key": "not-the-right-key-000"})

    assert response.status_code == 401


@pytest.mark.parametrize("key", [KEY, OTHER_KEY])
def test_valid_key_is_accepted(auth_enabled, cluster, key):
    response = client.get(URL, headers={"X-API-Key": key})

    assert response.status_code == 200


def test_key_check_runs_before_validation(auth_enabled, cluster):
    # Without a key, even an invalid request gets 401, not 422
    response = client.get("/api/v1/cluster/pods", params={"namespace": "Bad_Name"})

    assert response.status_code == 401


@pytest.mark.parametrize("path", ["/health", "/ready", "/metrics"])
def test_probes_and_metrics_stay_open(auth_enabled, cluster, path):
    response = client.get(path)

    assert response.status_code == 200


@pytest.mark.parametrize("path", [
    "/api/v1/cluster/pods",
    "/api/v1/cluster/pods/default/web",
    "/api/v1/cluster/pods/default/web/logs",
    "/api/v1/cluster/nodes",
    "/api/v1/cluster/services",
    "/api/v1/cluster/deployments",
    "/api/v1/cluster/namespaces",
    "/api/v1/cluster/events",
    "/api/v1/cluster/metrics/pods",
    "/api/v1/cluster/metrics/nodes",
])
def test_every_cluster_endpoint_is_protected(auth_enabled, path):
    response = client.get(path)

    assert response.status_code == 401


def test_cluster_endpoints_document_401():
    schema = client.get("/openapi.json").json()

    for path, operations in schema["paths"].items():
        if path.startswith("/api/v1/cluster"):
            assert "401" in operations["get"]["responses"], path


def test_is_valid_key():
    assert is_valid_key(KEY, [OTHER_KEY, KEY])
    assert not is_valid_key(KEY[:-1], [KEY])
    assert not is_valid_key(KEY, [])


def test_auth_enabled_without_keys_is_rejected():
    with pytest.raises(ValueError, match="KUBEOPS_API_KEYS is empty"):
        Settings(auth_enabled=True, api_keys="")


def test_short_api_keys_are_rejected():
    with pytest.raises(ValueError, match="at least 16 characters"):
        Settings(auth_enabled=True, api_keys="short")


def test_api_keys_are_hidden_from_repr():
    settings = Settings(auth_enabled=True, api_keys=KEY)

    assert KEY not in repr(settings)


def make_cors_app(origins):
    cors_app = FastAPI()
    add_cors(cors_app, Settings(cors_origins=origins))

    @cors_app.get("/items")
    def items():
        return []

    return TestClient(cors_app)


def test_cors_allows_configured_origin():
    cors_client = make_cors_app("https://dashboard.example")

    response = cors_client.options(
        "/items",
        headers={
            "Origin": "https://dashboard.example",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-API-Key"
        }
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://dashboard.example"


def test_cors_blocks_other_origins():
    cors_client = make_cors_app("https://dashboard.example")

    response = cors_client.get("/items", headers={"Origin": "https://evil.example"})

    assert "access-control-allow-origin" not in response.headers


def test_cors_exposes_continue_header():
    cors_client = make_cors_app("https://dashboard.example")

    response = cors_client.get("/items", headers={"Origin": "https://dashboard.example"})

    assert "X-Continue-Token" in response.headers["access-control-expose-headers"]


def test_no_cors_when_not_configured():
    cors_client = make_cors_app("")

    response = cors_client.get("/items", headers={"Origin": "https://dashboard.example"})

    assert "access-control-allow-origin" not in response.headers
