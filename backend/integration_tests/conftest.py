"""Integration tests against a real cluster (e.g. Kind in CI).

The backend runs inside the cluster as the fastapi-sa ServiceAccount, and
these tests call it over HTTP, so they check the code and the RBAC rules
together. The admin kubeconfig is only used to create and delete the test
objects. Without KUBEOPS_IT_API_URL every test is skipped.
"""

import pytest
from kubernetes import client, config
from kubernetes.client.exceptions import ApiException

from support import (
    API_KEY,
    API_URL,
    APP_NAME,
    IMAGE,
    LOG_MARKER,
    NAMESPACE,
    REPLICAS,
    BackendClient,
    eventually,
)


def pytest_collection_modifyitems(config, items):
    if API_URL:
        return

    skip = pytest.mark.skip(reason="KUBEOPS_IT_API_URL is not set")
    for item in items:
        item.add_marker(skip)


@pytest.fixture(scope="session")
def api():
    backend = BackendClient(API_URL, API_KEY)

    eventually(
        lambda: backend.get("/ready").status == 200,
        timeout=120,
        message="the backend /ready endpoint"
    )

    return backend


@pytest.fixture(scope="session")
def k8s():
    config.load_kube_config()

    return SimpleClients(client.CoreV1Api(), client.AppsV1Api())


class SimpleClients:
    def __init__(self, core, apps):
        self.core = core
        self.apps = apps


def delete_namespace_and_wait(core):
    try:
        core.delete_namespace(NAMESPACE)
    except ApiException as exc:
        if exc.status == 404:
            return
        raise

    def gone():
        try:
            core.read_namespace(NAMESPACE)
        except ApiException as exc:
            return exc.status == 404
        return False

    eventually(gone, timeout=180, message=f"namespace {NAMESPACE} to be deleted")


def build_deployment():
    labels = {"app": APP_NAME}

    container = client.V1Container(
        name="app",
        image=IMAGE,
        command=["sh", "-c", f"echo {LOG_MARKER}; sleep 3600"],
        resources=client.V1ResourceRequirements(
            requests={"cpu": "10m", "memory": "16Mi"},
            limits={"cpu": "100m", "memory": "64Mi"}
        )
    )

    return client.V1Deployment(
        metadata=client.V1ObjectMeta(name=APP_NAME, labels=labels),
        spec=client.V1DeploymentSpec(
            replicas=REPLICAS,
            selector=client.V1LabelSelector(match_labels=labels),
            template=client.V1PodTemplateSpec(
                metadata=client.V1ObjectMeta(labels=labels),
                spec=client.V1PodSpec(
                    containers=[container],
                    termination_grace_period_seconds=1
                )
            )
        )
    )


def build_service():
    return client.V1Service(
        metadata=client.V1ObjectMeta(name=APP_NAME),
        spec=client.V1ServiceSpec(
            selector={"app": APP_NAME},
            ports=[client.V1ServicePort(port=80, target_port=8080)]
        )
    )


@pytest.fixture(scope="session")
def it_namespace(k8s):
    # Start clean, in case an earlier run was interrupted
    delete_namespace_and_wait(k8s.core)

    k8s.core.create_namespace(
        client.V1Namespace(metadata=client.V1ObjectMeta(name=NAMESPACE))
    )
    k8s.apps.create_namespaced_deployment(NAMESPACE, build_deployment())
    k8s.core.create_namespaced_service(NAMESPACE, build_service())

    def deployment_ready():
        status = k8s.apps.read_namespaced_deployment(APP_NAME, NAMESPACE).status
        return (status.available_replicas or 0) == REPLICAS

    eventually(deployment_ready, timeout=180, message="the test Deployment")

    yield NAMESPACE

    # Don't wait here; the cluster is usually thrown away after CI
    try:
        k8s.core.delete_namespace(NAMESPACE)
    except ApiException:
        pass


@pytest.fixture(scope="session")
def it_pods(k8s, it_namespace):
    pods = k8s.core.list_namespaced_pod(
        it_namespace,
        label_selector=f"app={APP_NAME}"
    ).items

    return sorted(pod.metadata.name for pod in pods)
