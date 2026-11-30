
import logging

from fastapi import APIRouter

from app.api.params import NamespaceQuery
from app.services.kubernetes_service import get_core_v1_api
from app.schemas.pod import PodResponse


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cluster",
    tags=["Pods"]
)


@router.get("/pods", response_model=list[PodResponse])
def get_pods(namespace: NamespaceQuery = None):
    v1 = get_core_v1_api()

    if namespace:
        pods = v1.list_namespaced_pod(namespace)
    else:
        pods = v1.list_pod_for_all_namespaces()

    result = []

    for pod in pods.items:
        container_statuses = pod.status.container_statuses or []

        result.append(
            PodResponse(
                name=pod.metadata.name,
                namespace=pod.metadata.namespace,
                status=pod.status.phase,
                node=pod.spec.node_name,
                pod_ip=pod.status.pod_ip,
                ready_containers=sum(
                    1 for status in container_statuses if status.ready
                ),
                total_containers=len(pod.spec.containers or []),
                restart_count=sum(
                    status.restart_count or 0
                    for status in container_statuses
                )
            )
        )

    logger.info("Successfully retrieved %d pods", len(result))

    return result
