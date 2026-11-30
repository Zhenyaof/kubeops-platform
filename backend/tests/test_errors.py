from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from kubernetes.client.exceptions import ApiException
from urllib3.exceptions import MaxRetryError

from app.main import app
from app.api.routes import nodes, pods

client = TestClient(app)


def test_cluster_unavailable_returns_503(monkeypatch):
    mock_api = MagicMock()
    mock_api.list_pod_for_all_namespaces.side_effect = MaxRetryError(
        pool=None,
        url="/api/v1/pods"
    )

    monkeypatch.setattr(pods, "get_core_v1_api", lambda: mock_api)

    response = client.get("/api/v1/cluster/pods")

    assert response.status_code == 503
    assert response.json() == {"detail": "Kubernetes cluster is unavailable"}


def test_forbidden_message_names_the_resource(monkeypatch):
    mock_api = MagicMock()
    mock_api.list_node.side_effect = ApiException(
        status=403,
        reason="Forbidden"
    )

    monkeypatch.setattr(nodes, "get_core_v1_api", lambda: mock_api)

    response = client.get("/api/v1/cluster/nodes")

    assert response.status_code == 403
    assert response.json() == {
        "detail": "You don't have permission to access nodes"
    }
