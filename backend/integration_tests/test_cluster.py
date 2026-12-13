import pytest

from support import (
    API_KEY,
    APP_NAME,
    EXPECT_METRICS,
    IMAGE,
    LOG_MARKER,
    NAMESPACE,
    REPLICAS,
    eventually,
)


CLUSTER = "/api/v1/cluster"


# Health, readiness and authentication

def test_health(api):
    response = api.get("/health")

    assert response.status == 200
    assert response.json()["status"] == "healthy"


def test_ready_reports_kubernetes_version(api):
    response = api.get("/ready")

    assert response.status == 200
    assert response.json()["kubernetes_version"].startswith("v")


@pytest.mark.skipif(not API_KEY, reason="auth is disabled (no KUBEOPS_IT_API_KEY)")
def test_missing_api_key_returns_401(api):
    response = api.get(f"{CLUSTER}/namespaces", with_key=False)

    assert response.status == 401


@pytest.mark.skipif(not API_KEY, reason="auth is disabled (no KUBEOPS_IT_API_KEY)")
def test_wrong_api_key_returns_401(api):
    response = api.get(
        f"{CLUSTER}/namespaces",
        headers={"X-API-Key": "definitely-not-the-right-key"},
        with_key=False
    )

    assert response.status == 401


def test_request_id_is_returned(api):
    response = api.get("/health", headers={"X-Request-ID": "kubeops-it-1"})

    assert response.headers["X-Request-ID"] == "kubeops-it-1"


# Cluster resources

def test_namespaces(api, it_namespace):
    response = api.get(f"{CLUSTER}/namespaces")

    assert response.status == 200
    namespaces = {ns["name"]: ns for ns in response.json()}
    assert namespaces[it_namespace]["status"] == "Active"
    assert "kube-system" in namespaces


def test_nodes_are_ready(api):
    response = api.get(f"{CLUSTER}/nodes")

    assert response.status == 200
    nodes = response.json()
    assert nodes
    assert any(node["status"] == "Ready" for node in nodes)
    assert all(node["kubelet_version"] for node in nodes)


def test_pods_in_namespace(api, it_namespace, it_pods):
    response = api.get(f"{CLUSTER}/pods", params={"namespace": it_namespace})

    assert response.status == 200
    pods = response.json()
    assert sorted(pod["name"] for pod in pods) == it_pods

    for pod in pods:
        assert pod["namespace"] == it_namespace
        assert pod["status"] == "Running"
        assert pod["ready_containers"] == pod["total_containers"] == 1
        assert pod["node"]
        assert pod["pod_ip"]


def test_deployment_rollout_complete(api, it_namespace):
    def complete():
        response = api.get(f"{CLUSTER}/deployments", params={"namespace": it_namespace})
        assert response.status == 200

        [deployment] = [d for d in response.json() if d["name"] == APP_NAME]
        return deployment["rollout_status"] == "complete" and deployment

    deployment = eventually(complete, timeout=60, message="rollout complete")

    assert deployment["desired_replicas"] == REPLICAS
    assert deployment["ready_replicas"] == REPLICAS


def test_services(api, it_namespace):
    response = api.get(f"{CLUSTER}/services", params={"namespace": it_namespace})

    assert response.status == 200
    [service] = response.json()
    assert service["name"] == APP_NAME
    assert service["type"] == "ClusterIP"
    assert service["ports"] == [80]


def test_pod_details(api, it_namespace, it_pods):
    response = api.get(f"{CLUSTER}/pods/{it_namespace}/{it_pods[0]}")

    assert response.status == 200
    pod = response.json()
    assert pod["start_time"]

    conditions = {c["type"]: c["status"] for c in pod["conditions"]}
    assert conditions["Ready"] == "True"

    [container] = pod["containers"]
    assert container["name"] == "app"
    assert container["image"] == IMAGE
    assert container["state"] == "running"
    assert container["ready"] is True


def test_pod_logs(api, it_namespace, it_pods):
    def logs():
        response = api.get(
            f"{CLUSTER}/pods/{it_namespace}/{it_pods[0]}/logs",
            params={"tail_lines": 10}
        )
        assert response.status == 200
        return LOG_MARKER in response.json()["logs"] and response.json()

    data = eventually(logs, timeout=30, message="the log line")

    assert data["container"] == "app"


def test_previous_logs_without_restart_returns_400(api, it_namespace, it_pods):
    # The container never restarted, so there is no previous log
    response = api.get(
        f"{CLUSTER}/pods/{it_namespace}/{it_pods[0]}/logs",
        params={"previous": "true"}
    )

    assert response.status == 400
    assert response.json()["detail"]


def test_pod_events(api, it_namespace, it_pods):
    def events():
        response = api.get(
            f"{CLUSTER}/events",
            params={"namespace": it_namespace, "kind": "Pod", "name": it_pods[0]}
        )
        assert response.status == 200
        return response.json()

    found = eventually(events, timeout=30, message="Pod events")

    assert all(event["object_name"] == it_pods[0] for event in found)
    assert {"Scheduled", "Pulled", "Created", "Started"} & {e["reason"] for e in found}


def test_pagination_with_real_continue_token(api, it_namespace):
    first = api.get(f"{CLUSTER}/pods", params={"namespace": it_namespace, "limit": 1})

    assert first.status == 200
    assert len(first.json()) == 1
    token = first.headers.get("X-Continue-Token")
    assert token, "Kubernetes should return a continue token when more Pods exist"

    second = api.get(
        f"{CLUSTER}/pods",
        params={"namespace": it_namespace, "limit": 1, "continue": token}
    )

    assert second.status == 200
    assert len(second.json()) == 1
    assert second.json()[0]["name"] != first.json()[0]["name"]


def test_missing_pod_returns_404(api, it_namespace):
    response = api.get(f"{CLUSTER}/pods/{it_namespace}/does-not-exist")

    assert response.status == 404


def test_invalid_name_returns_422(api):
    response = api.get(f"{CLUSTER}/pods", params={"namespace": "Not_Valid"})

    assert response.status == 422


# Resource metrics (needs metrics-server)

needs_metrics = pytest.mark.skipif(
    not EXPECT_METRICS,
    reason="KUBEOPS_IT_EXPECT_METRICS is not true"
)


@needs_metrics
def test_pod_metrics(api, it_namespace, it_pods):
    # metrics-server needs about a minute before the first values exist
    def pod_metrics():
        response = api.get(f"{CLUSTER}/metrics/pods", params={"namespace": it_namespace})
        assert response.status == 200
        pods = response.json()
        return len(pods) == REPLICAS and pods

    pods = eventually(pod_metrics, timeout=180, interval=5, message="Pod metrics")

    assert sorted(pod["name"] for pod in pods) == it_pods

    for pod in pods:
        assert pod["namespace"] == NAMESPACE
        assert pod["memory_bytes"] > 0
        assert pod["containers"][0]["name"] == "app"


@needs_metrics
def test_node_metrics(api):
    def node_metrics():
        response = api.get(f"{CLUSTER}/metrics/nodes")
        assert response.status == 200
        return response.json()

    nodes = eventually(node_metrics, timeout=180, interval=5, message="Node metrics")

    for node in nodes:
        assert node["cpu_millicores"] > 0
        assert node["memory_bytes"] > 0
        assert node["cpu_allocatable_millicores"] > 0
        assert 0 < node["memory_percent"] <= 100
