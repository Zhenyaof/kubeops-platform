
import logging

from fastapi import APIRouter, Response

from app.api.pagination import pagination_args, set_continue_header
from app.api.params import (
    ContinueQuery,
    LimitQuery,
    NamespacePath,
    NamespaceQuery,
    PodNamePath
)
from app.api.responses import CLUSTER_ERRORS, error_responses
from app.services.kubernetes_service import get_core_v1_api
from app.schemas.pod import (
    ContainerDetail,
    PodCondition,
    PodDetailResponse,
    PodResponse
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cluster",
    tags=["Pods"]
)


def get_pod_summary(pod):
    container_statuses = pod.status.container_statuses or []

    return {
        "name": pod.metadata.name,
        "namespace": pod.metadata.namespace,
        "status": pod.status.phase,
        "node": pod.spec.node_name,
        "pod_ip": pod.status.pod_ip,
        "ready_containers": sum(
            1 for status in container_statuses if status.ready
        ),
        "total_containers": len(pod.spec.containers or []),
        "restart_count": sum(
            status.restart_count or 0
            for status in container_statuses
        )
    }


def get_container_detail(container, status):
    # A container has no status until the Pod is scheduled
    if status is None:
        return ContainerDetail(name=container.name, image=container.image)

    detail = ContainerDetail(
        name=container.name,
        image=container.image,
        ready=bool(status.ready),
        restart_count=status.restart_count or 0
    )

    state = status.state

    if state and state.running:
        detail.state = "running"
    elif state and state.waiting:
        detail.state = "waiting"
        detail.state_reason = state.waiting.reason
        detail.state_message = state.waiting.message
    elif state and state.terminated:
        detail.state = "terminated"
        detail.state_reason = state.terminated.reason
        detail.state_message = state.terminated.message

    # Why the previous run of the container stopped, e.g. OOMKilled
    last_state = status.last_state

    if last_state and last_state.terminated:
        detail.last_termination_reason = last_state.terminated.reason
        detail.last_termination_exit_code = last_state.terminated.exit_code

    return detail


@router.get(
    "/pods",
    response_model=list[PodResponse],
    summary="List Pods",
    responses=error_responses(410, *CLUSTER_ERRORS)
)
def get_pods(
    response: Response,
    namespace: NamespaceQuery = None,
    limit: LimitQuery = None,
    continue_token: ContinueQuery = None
):
    """Pods in all namespaces, or in one namespace when `namespace` is set.
    Includes ready/total containers and the total restart count."""
    v1 = get_core_v1_api()

    page = pagination_args(limit, continue_token)

    if namespace:
        pods = v1.list_namespaced_pod(namespace, **page)
    else:
        pods = v1.list_pod_for_all_namespaces(**page)

    set_continue_header(response, pods)

    result = [PodResponse(**get_pod_summary(pod)) for pod in pods.items]

    logger.info("Successfully retrieved %d pods", len(result))

    return result


@router.get(
    "/pods/{namespace}/{pod_name}",
    response_model=PodDetailResponse,
    summary="Get Pod details",
    responses=error_responses(404, *CLUSTER_ERRORS)
)
def get_pod(namespace: NamespacePath, pod_name: PodNamePath):
    """One Pod with its conditions and the state of each container,
    including why the last run stopped (e.g. `OOMKilled`)."""
    v1 = get_core_v1_api()

    pod = v1.read_namespaced_pod(pod_name, namespace)

    statuses = {
        status.name: status
        for status in pod.status.container_statuses or []
    }

    logger.info("Successfully retrieved pod %s/%s", namespace, pod_name)

    return PodDetailResponse(
        **get_pod_summary(pod),
        start_time=pod.status.start_time,
        conditions=[
            PodCondition(
                type=condition.type,
                status=condition.status,
                reason=condition.reason,
                message=condition.message,
                last_transition_time=condition.last_transition_time
            )
            for condition in pod.status.conditions or []
        ],
        containers=[
            get_container_detail(container, statuses.get(container.name))
            for container in pod.spec.containers or []
        ]
    )
