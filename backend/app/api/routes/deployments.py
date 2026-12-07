import logging

from fastapi import APIRouter, Response

from app.api.pagination import pagination_args, set_continue_header
from app.api.params import ContinueQuery, LimitQuery, NamespaceQuery
from app.api.responses import CLUSTER_ERRORS, error_responses
from app.services.kubernetes_service import get_apps_v1_api
from app.schemas.deployment import DeploymentResponse


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cluster",
    tags=["Deployments"]
)


def get_desired_replicas(deployment):
    # Kubernetes defaults spec.replicas to 1 when it is not set
    if deployment.spec.replicas is None:
        return 1

    return deployment.spec.replicas


def get_rollout_status(deployment):
    # Based on "kubectl rollout status", but stricter: the rollout is only
    # complete once replica counts match exactly, so excess replicas still
    # being scaled down count as progressing
    status = deployment.status
    desired = get_desired_replicas(deployment)
    updated = status.updated_replicas or 0
    total = status.replicas or 0
    available = status.available_replicas or 0

    for condition in status.conditions or []:
        if (
            condition.type == "Progressing"
            and condition.status == "False"
            and condition.reason == "ProgressDeadlineExceeded"
        ):
            return "failed"

    if (status.observed_generation or 0) < (deployment.metadata.generation or 0):
        return "progressing"

    if (
        updated != desired
        or total != updated
        or available != updated
    ):
        return "progressing"

    return "complete"


@router.get(
    "/deployments",
    response_model=list[DeploymentResponse],
    summary="List Deployments",
    responses=error_responses(410, *CLUSTER_ERRORS)
)
def get_deployments(
    response: Response,
    namespace: NamespaceQuery = None,
    limit: LimitQuery = None,
    continue_token: ContinueQuery = None
):
    """Deployments with replica counts and rollout status:
    `complete`, `progressing` or `failed` (progress deadline exceeded)."""
    apps_v1 = get_apps_v1_api()

    page = pagination_args(limit, continue_token)

    if namespace:
        deployments = apps_v1.list_namespaced_deployment(namespace, **page)
    else:
        deployments = apps_v1.list_deployment_for_all_namespaces(**page)

    set_continue_header(response, deployments)

    result = []

    for deployment in deployments.items:
        status = deployment.status

        result.append(
            DeploymentResponse(
                name=deployment.metadata.name,
                namespace=deployment.metadata.namespace,
                desired_replicas=get_desired_replicas(deployment),
                ready_replicas=status.ready_replicas or 0,
                available_replicas=status.available_replicas or 0,
                updated_replicas=status.updated_replicas or 0,
                rollout_status=get_rollout_status(deployment)
            )
        )

    logger.info("Successfully retrieved %d deployments", len(result))

    return result
