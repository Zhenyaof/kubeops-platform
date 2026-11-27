from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException

from app.main import app
from app.api.routes import deployments

client = TestClient(app)


def make_deployment(
    name="web",
    desired=3,
    replicas=3,
    updated=3,
    ready=3,
    available=3,
    generation=2,
    observed_generation=2,
    conditions=None
):
    return SimpleNamespace(
        metadata=SimpleNamespace(
            name=name,
            namespace="default",
            generation=generation
        ),
        spec=SimpleNamespace(
            replicas=desired
        ),
        status=SimpleNamespace(
            replicas=replicas,
            updated_replicas=updated,
            ready_replicas=ready,
            available_replicas=available,
            observed_generation=observed_generation,
            conditions=conditions
        )
    )


def mock_api_with(monkeypatch, items):
    mock_api = MagicMock()
    mock_api.list_deployment_for_all_namespaces.return_value = SimpleNamespace(
        items=items
    )

    monkeypatch.setattr(
        deployments,
        "get_apps_v1_api",
        lambda: mock_api
    )

    return mock_api


def get_single_deployment():
    response = client.get("/api/v1/cluster/deployments")

    assert response.status_code == 200

    return response.json()[0]


def test_get_deployments_success(monkeypatch):
    mock_api_with(monkeypatch, [make_deployment()])

    response = client.get("/api/v1/cluster/deployments")

    assert response.status_code == 200
    assert response.json() == [
        {
            "name": "web",
            "namespace": "default",
            "desired_replicas": 3,
            "ready_replicas": 3,
            "available_replicas": 3,
            "updated_replicas": 3,
            "rollout_status": "complete"
        }
    ]


def test_rollout_in_progress(monkeypatch):
    # Only 1 of 3 Pods has the new version so far
    deployment = make_deployment(updated=1, ready=2, available=2)
    mock_api_with(monkeypatch, [deployment])

    data = get_single_deployment()

    assert data["updated_replicas"] == 1
    assert data["rollout_status"] == "progressing"


def test_rollout_waiting_for_old_pods(monkeypatch):
    # All new Pods are up, but an old Pod is still terminating
    deployment = make_deployment(replicas=4)
    mock_api_with(monkeypatch, [deployment])

    assert get_single_deployment()["rollout_status"] == "progressing"


def test_rollout_not_observed_yet(monkeypatch):
    # The controller has not seen the latest spec change yet
    deployment = make_deployment(generation=3, observed_generation=2)
    mock_api_with(monkeypatch, [deployment])

    assert get_single_deployment()["rollout_status"] == "progressing"


def test_rollout_scaling_down_excess_replicas(monkeypatch):
    # Scaled from 5 to 3 replicas: 2 extra Pods are still shutting down
    deployment = make_deployment(desired=3, replicas=5, updated=5, available=5)
    mock_api_with(monkeypatch, [deployment])

    assert get_single_deployment()["rollout_status"] == "progressing"


def test_progressing_condition_true_is_not_failed(monkeypatch):
    # Only a Progressing condition with status "False" means the rollout failed
    deployment = make_deployment(
        conditions=[
            SimpleNamespace(
                type="Progressing",
                status="True",
                reason="ProgressDeadlineExceeded"
            )
        ]
    )
    mock_api_with(monkeypatch, [deployment])

    assert get_single_deployment()["rollout_status"] == "complete"


def test_rollout_failed(monkeypatch):
    deployment = make_deployment(
        updated=1,
        ready=2,
        available=2,
        conditions=[
            SimpleNamespace(
                type="Progressing",
                status="False",
                reason="ProgressDeadlineExceeded"
            )
        ]
    )
    mock_api_with(monkeypatch, [deployment])

    assert get_single_deployment()["rollout_status"] == "failed"


def test_new_deployment_with_empty_status(monkeypatch):
    # A just-created Deployment has no counts in its status yet
    deployment = make_deployment(
        desired=None,
        replicas=None,
        updated=None,
        ready=None,
        available=None,
        generation=1,
        observed_generation=None
    )
    mock_api_with(monkeypatch, [deployment])

    data = get_single_deployment()

    assert data["desired_replicas"] == 1
    assert data["ready_replicas"] == 0
    assert data["available_replicas"] == 0
    assert data["updated_replicas"] == 0
    assert data["rollout_status"] == "progressing"


def test_scaled_to_zero_is_complete(monkeypatch):
    deployment = make_deployment(
        desired=0,
        replicas=None,
        updated=None,
        ready=None,
        available=None
    )
    mock_api_with(monkeypatch, [deployment])

    data = get_single_deployment()

    assert data["desired_replicas"] == 0
    assert data["rollout_status"] == "complete"


def test_get_deployments_empty(monkeypatch):
    mock_api_with(monkeypatch, [])

    response = client.get("/api/v1/cluster/deployments")

    assert response.status_code == 200
    assert response.json() == []


def test_deployments_without_kubernetes_config(monkeypatch):
    def mock_get_apps_v1_api():
        raise ConfigException("Kubernetes config not found")

    monkeypatch.setattr(
        deployments,
        "get_apps_v1_api",
        mock_get_apps_v1_api
    )

    response = client.get("/api/v1/cluster/deployments")

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Kubernetes configuration is missing or invalid"
    }


def test_deployments_forbidden(monkeypatch):
    mock_api = mock_api_with(monkeypatch, [])
    mock_api.list_deployment_for_all_namespaces.side_effect = ApiException(
        status=403,
        reason="Forbidden"
    )

    response = client.get("/api/v1/cluster/deployments")

    assert response.status_code == 403
    assert response.json()["detail"] == "You don't have permission to access deployments"


def test_deployments_api_error(monkeypatch):
    mock_api = mock_api_with(monkeypatch, [])
    mock_api.list_deployment_for_all_namespaces.side_effect = ApiException(
        status=500,
        reason="Internal Server Error"
    )

    response = client.get("/api/v1/cluster/deployments")

    assert response.status_code == 500
    assert response.json()["detail"] == "Kubernetes API error"
