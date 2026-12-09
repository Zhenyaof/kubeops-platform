import logging

from fastapi import APIRouter, Response

from app.api.pagination import pagination_args, set_continue_header
from app.api.params import ContinueQuery, LimitQuery
from app.api.responses import CLUSTER_ERRORS, error_responses
from app.services.kubernetes_service import get_core_v1_api
from app.schemas.namespace import NamespaceResponse


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cluster",
    tags=["Namespaces"]
)


@router.get(
    "/namespaces",
    response_model=list[NamespaceResponse],
    summary="List Namespaces",
    responses=error_responses(410, *CLUSTER_ERRORS)
)
def get_namespaces(
    response: Response,
    limit: LimitQuery = None,
    continue_token: ContinueQuery = None
):
    """All namespaces with their phase (`Active` or `Terminating`) and
    creation time."""
    v1 = get_core_v1_api()

    namespaces = v1.list_namespace(**pagination_args(limit, continue_token))

    set_continue_header(response, namespaces)

    result = []

    for namespace in namespaces.items:
        result.append(
            NamespaceResponse(
                name=namespace.metadata.name,
                status=namespace.status.phase if namespace.status else None,
                created_at=namespace.metadata.creation_timestamp
            )
        )

    logger.info("Successfully retrieved %d namespaces", len(result))

    return result
