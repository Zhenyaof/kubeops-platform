import logging

from fastapi import APIRouter, HTTPException
from kubernetes.client.exceptions import ApiException
from kubernetes.utils import parse_quantity

from app.api.params import NamespaceQuery
from app.api.responses import CLUSTER_ERRORS, error_responses
from app.services.kubernetes_service import get_core_v1_api, get_custom_objects_api
from app.schemas.metrics import ContainerUsage, NodeMetricsResponse, PodMetricsResponse


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cluster",
    tags=["Metrics"]
)

METRICS_GROUP = "metrics.k8s.io"
METRICS_VERSION = "v1beta1"

METRICS_UNAVAILABLE = (
    "Metrics API is not available. Is metrics-server installed and running?"
)


def metrics_responses():
    # Same errors as other endpoints, but 503 also covers metrics-server
    responses = error_responses(*CLUSTER_ERRORS)
    responses[503] = {
        **responses[503],
        "description": (
            "metrics-server is not installed or not answering, or the "
            "cluster is unreachable"
        ),
        "content": {
            "application/json": {"example": {"detail": METRICS_UNAVAILABLE}}
        }
    }

    return responses


def to_millicores(quantity):
    # "250m" -> 250, "2" -> 2000, "123456789n" (nanocores) -> 123
    if not quantity:
        return 0

    return round(parse_quantity(quantity) * 1000)


def to_bytes(quantity):
    # "512Mi" -> 536870912, "8135000Ki" -> 8330240000
    if not quantity:
        return 0

    return round(parse_quantity(quantity))


def to_percent(used, total):
    if not total:
        return None

    return round(used * 100 / total, 1)


def list_metrics(plural, namespace=None):
    api = get_custom_objects_api()

    try:
        if namespace:
            return api.list_namespaced_custom_object(
                METRICS_GROUP, METRICS_VERSION, namespace, plural
            )

        return api.list_cluster_custom_object(
            METRICS_GROUP, METRICS_VERSION, plural
        )
    except ApiException as exc:
        # 404: the metrics API is not registered (metrics-server missing)
        # 503: it is registered but metrics-server is not answering
        if exc.status in (404, 503):
            logger.warning("Metrics API unavailable (status %s)", exc.status)

            raise HTTPException(status_code=503, detail=METRICS_UNAVAILABLE)

        raise


def to_pod_metrics(item):
    containers = [
        ContainerUsage(
            name=container.get("name", ""),
            cpu_millicores=to_millicores((container.get("usage") or {}).get("cpu")),
            memory_bytes=to_bytes((container.get("usage") or {}).get("memory"))
        )
        for container in item.get("containers") or []
    ]
    metadata = item.get("metadata") or {}

    return PodMetricsResponse(
        name=metadata.get("name", ""),
        namespace=metadata.get("namespace", ""),
        cpu_millicores=sum(c.cpu_millicores for c in containers),
        memory_bytes=sum(c.memory_bytes for c in containers),
        containers=containers,
        timestamp=item.get("timestamp"),
        window=item.get("window")
    )


@router.get(
    "/metrics/pods",
    response_model=list[PodMetricsResponse],
    summary="Pod CPU and memory usage",
    responses=metrics_responses()
)
def get_pod_metrics(namespace: NamespaceQuery = None):
    """Current CPU (millicores) and memory (bytes) usage of every Pod and
    its containers, from metrics-server. Like `kubectl top pods`."""
    metrics = list_metrics("pods", namespace)

    result = [to_pod_metrics(item) for item in metrics.get("items", [])]
    result.sort(key=lambda pod: (pod.namespace, pod.name))

    logger.info("Successfully retrieved metrics for %d pods", len(result))

    return result


@router.get(
    "/metrics/nodes",
    response_model=list[NodeMetricsResponse],
    summary="Node CPU and memory usage",
    responses=metrics_responses()
)
def get_node_metrics():
    """Current CPU and memory usage of every Node, and the percentage of
    its allocatable capacity. Like `kubectl top nodes`."""
    metrics = list_metrics("nodes")

    # Allocatable = what Pods may use, after the system reservations
    allocatable = {
        node.metadata.name: (node.status.allocatable if node.status else None) or {}
        for node in get_core_v1_api().list_node().items
    }

    result = []

    for item in metrics.get("items", []):
        name = (item.get("metadata") or {}).get("name", "")
        usage = item.get("usage") or {}
        capacity = allocatable.get(name, {})

        cpu = to_millicores(usage.get("cpu"))
        memory = to_bytes(usage.get("memory"))
        cpu_allocatable = to_millicores(capacity.get("cpu")) or None
        memory_allocatable = to_bytes(capacity.get("memory")) or None

        result.append(
            NodeMetricsResponse(
                name=name,
                cpu_millicores=cpu,
                memory_bytes=memory,
                cpu_allocatable_millicores=cpu_allocatable,
                memory_allocatable_bytes=memory_allocatable,
                cpu_percent=to_percent(cpu, cpu_allocatable),
                memory_percent=to_percent(memory, memory_allocatable),
                timestamp=item.get("timestamp"),
                window=item.get("window")
            )
        )

    result.sort(key=lambda node: node.name)

    logger.info("Successfully retrieved metrics for %d nodes", len(result))

    return result
