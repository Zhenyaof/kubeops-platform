import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.api.params import ContainerQuery, NamespacePath, PodNamePath
from app.api.responses import CLUSTER_ERRORS, error_responses
from app.services.kubernetes_service import get_core_v1_api
from app.schemas.pod_log import PodLogResponse


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cluster",
    tags=["Pod Logs"]
)

# Upper limit on the log size returned in one response (1 MiB)
MAX_LOG_BYTES = 1024 * 1024


def get_container_names(pod):
    containers = pod.spec.containers or []
    init_containers = pod.spec.init_containers or []

    return [container.name for container in containers + init_containers]


def choose_container(pod, container):
    names = get_container_names(pod)

    if container is None:
        # Only pick a container automatically when there is just one
        if len(pod.spec.containers or []) == 1:
            return pod.spec.containers[0].name

        raise HTTPException(
            status_code=400,
            detail=(
                "Pod has more than one container, choose one with the "
                f"container parameter: {', '.join(names)}"
            )
        )

    if container not in names:
        raise HTTPException(
            status_code=404,
            detail=f"Container '{container}' not found in this Pod"
        )

    return container


@router.get(
    "/pods/{namespace}/{pod_name}/logs",
    response_model=PodLogResponse,
    summary="Get Pod logs",
    responses=error_responses(400, 404, *CLUSTER_ERRORS)
)
def get_pod_logs(
    namespace: NamespacePath,
    pod_name: PodNamePath,
    container: ContainerQuery = None,
    tail_lines: Annotated[
        int,
        Query(ge=1, le=5000, description="Number of lines from the end of the log")
    ] = 100,
    previous: Annotated[
        bool,
        Query(description="Return the log of the previous, crashed container")
    ] = False
):
    """The last `tail_lines` lines of one container's log. `container` is
    required when the Pod has more than one container. Capped at 1 MiB."""
    v1 = get_core_v1_api()

    pod = v1.read_namespaced_pod(pod_name, namespace)

    container = choose_container(pod, container)

    logs = v1.read_namespaced_pod_log(
        pod_name,
        namespace,
        container=container,
        tail_lines=tail_lines,
        previous=previous,
        limit_bytes=MAX_LOG_BYTES
    )

    logger.info(
        "Successfully retrieved logs for %s/%s container %s",
        namespace,
        pod_name,
        container
    )

    return PodLogResponse(
        pod=pod_name,
        namespace=namespace,
        container=container,
        previous=previous,
        tail_lines=tail_lines,
        logs=logs or ""
    )
