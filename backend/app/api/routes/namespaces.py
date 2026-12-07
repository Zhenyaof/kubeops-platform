import logging

from fastapi import APIRouter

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
    responses=error_responses(*CLUSTER_ERRORS)
)
def get_namespaces():
    """All namespaces with their phase (`Active` or `Terminating`) and
    creation time."""
    v1 = get_core_v1_api()

    namespaces = v1.list_namespace()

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
