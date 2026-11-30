from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from kubernetes.client.exceptions import ApiException

from app.main import app
from app.api.routes import pods

client = TestClient(app)

URL = "/api/v1/cluster/pods/default/web-7d9f"
STARTED = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)


def make_state(running=None, waiting=None, terminated=None):
    return SimpleNamespace(
        running=running,
        waiting=waiting,
        terminated=terminated
    )


def make_container_status(name, ready=True, restart_count=0, state=None, last_state=None):
    return SimpleNamespace(
        name=name,
        ready=ready,
        restart_count=restart_count,
        state=state or make_state(running=SimpleNamespace(started_at=STARTED)),
        last_state=last_state or make_state()
    )


def make_pod(phase="Running", container_statuses=None, conditions=None, containers=("app",)):
    return SimpleNamespace(
        metadata=SimpleNamespace(
            name="web-7d9f",
            namespace="default"
        ),
        spec=SimpleNamespace(
            node_name="worker-01",
            containers=[
                SimpleNamespace(name=name, image=f"example/{name}:1.0")
                for name in containers
            ]
        ),
        status=SimpleNamespace(
            phase=phase,
            pod_ip="10.244.0.5",
            start_time=STARTED,
            container_statuses=container_statuses,
            conditions=conditions
        )
    )


def mock_api_with(monkeypatch, pod):
    mock_api = MagicMock()
    mock_api.read_namespaced_pod.return_value = pod

    monkeypatch.setattr(
        pods,
        "get_core_v1_api",
        lambda: mock_api
    )

    return mock_api


def test_get_pod_success(monkeypatch):
    pod = make_pod(
        container_statuses=[make_container_status("app")],
        conditions=[
            SimpleNamespace(
                type="Ready",
                status="True",
                reason=None,
                message=None,
                last_transition_time=STARTED
            )
        ]
    )
    mock_api = mock_api_with(monkeypatch, pod)

    response = client.get(URL)

    assert response.status_code == 200
    mock_api.read_namespaced_pod.assert_called_once_with("web-7d9f", "default")
    assert response.json() == {
        "name": "web-7d9f",
        "namespace": "default",
        "status": "Running",
        "node": "worker-01",
        "pod_ip": "10.244.0.5",
        "ready_containers": 1,
        "total_containers": 1,
        "restart_count": 0,
        "start_time": "2026-11-01T12:00:00Z",
        "conditions": [
            {
                "type": "Ready",
                "status": "True",
                "reason": None,
                "message": None,
                "last_transition_time": "2026-11-01T12:00:00Z"
            }
        ],
        "containers": [
            {
                "name": "app",
                "image": "example/app:1.0",
                "ready": True,
                "restart_count": 0,
                "state": "running",
                "state_reason": None,
                "state_message": None,
                "last_termination_reason": None,
                "last_termination_exit_code": None
            }
        ]
    }


def test_crashing_container_shows_reason(monkeypatch):
    # The container keeps crashing because it runs out of memory
    status = make_container_status(
        "app",
        ready=False,
        restart_count=5,
        state=make_state(
            waiting=SimpleNamespace(
                reason="CrashLoopBackOff",
                message="back-off 5m0s restarting failed container"
            )
        ),
        last_state=make_state(
            terminated=SimpleNamespace(
                reason="OOMKilled",
                message=None,
                exit_code=137
            )
        )
    )
    mock_api_with(monkeypatch, make_pod(container_statuses=[status]))

    container = client.get(URL).json()["containers"][0]

    assert container["state"] == "waiting"
    assert container["state_reason"] == "CrashLoopBackOff"
    assert container["restart_count"] == 5
    assert container["last_termination_reason"] == "OOMKilled"
    assert container["last_termination_exit_code"] == 137


def test_completed_container(monkeypatch):
    status = make_container_status(
        "app",
        ready=False,
        state=make_state(
            terminated=SimpleNamespace(
                reason="Completed",
                message=None,
                exit_code=0
            )
        )
    )
    mock_api_with(monkeypatch, make_pod(phase="Succeeded", container_statuses=[status]))

    container = client.get(URL).json()["containers"][0]

    assert container["state"] == "terminated"
    assert container["state_reason"] == "Completed"


def test_pending_pod_without_container_statuses(monkeypatch):
    # The Pod could not be scheduled, so its containers have no status yet
    pod = make_pod(
        phase="Pending",
        container_statuses=None,
        conditions=[
            SimpleNamespace(
                type="PodScheduled",
                status="False",
                reason="Unschedulable",
                message="0/1 nodes are available: insufficient memory",
                last_transition_time=STARTED
            )
        ],
        containers=("app", "sidecar")
    )
    mock_api_with(monkeypatch, pod)

    data = client.get(URL).json()

    assert data["status"] == "Pending"
    assert data["conditions"][0]["reason"] == "Unschedulable"
    assert [c["name"] for c in data["containers"]] == ["app", "sidecar"]
    assert all(c["state"] == "unknown" for c in data["containers"])
    assert data["ready_containers"] == 0
    assert data["total_containers"] == 2


def test_pod_not_found(monkeypatch):
    mock_api = mock_api_with(monkeypatch, None)
    mock_api.read_namespaced_pod.side_effect = ApiException(
        status=404,
        reason="Not Found"
    )

    response = client.get(URL)

    assert response.status_code == 404
    assert response.json() == {"detail": "Kubernetes resource not found"}


def test_pod_forbidden(monkeypatch):
    mock_api = mock_api_with(monkeypatch, None)
    mock_api.read_namespaced_pod.side_effect = ApiException(
        status=403,
        reason="Forbidden"
    )

    response = client.get(URL)

    assert response.status_code == 403
    assert response.json()["detail"] == "You don't have permission to access pods"


@pytest.mark.parametrize("url", [
    "/api/v1/cluster/pods/Default/web-7d9f",     # uppercase namespace
    "/api/v1/cluster/pods/my_ns/web-7d9f",       # underscore in namespace
    "/api/v1/cluster/pods/default/Web",          # uppercase pod name
    "/api/v1/cluster/pods/default/web_1",        # underscore in pod name
    "/api/v1/cluster/pods/default/-web",         # must start with a letter or number
    "/api/v1/cluster/pods/default/" + "a" * 254, # longer than 253 characters
])
def test_invalid_names_return_422(monkeypatch, url):
    mock_api = mock_api_with(monkeypatch, None)

    response = client.get(url)

    assert response.status_code == 422
    mock_api.read_namespaced_pod.assert_not_called()


def test_pod_name_with_dots_is_valid(monkeypatch):
    mock_api = mock_api_with(monkeypatch, make_pod(container_statuses=[]))

    response = client.get("/api/v1/cluster/pods/default/web.v2")

    assert response.status_code == 200
    mock_api.read_namespaced_pod.assert_called_once_with("web.v2", "default")
