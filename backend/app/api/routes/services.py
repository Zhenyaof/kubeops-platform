import logging

from fastapi import APIRouter, Response

from app.api.pagination import pagination_args, set_continue_header
from app.api.params import ContinueQuery, LimitQuery, NamespaceQuery
from app.api.responses import CLUSTER_ERRORS, error_responses
from app.services.kubernetes_service import get_core_v1_api
from app.schemas.service import ServiceResponse


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cluster",
    tags=["Services"]
)


@router.get(
    "/services",
    response_model=list[ServiceResponse],
    summary="List Services",
    responses=error_responses(410, *CLUSTER_ERRORS)
)
def get_services(
    response: Response,
    namespace: NamespaceQuery = None,
    limit: LimitQuery = None,
    continue_token: ContinueQuery = None
):
    """Services in all namespaces, or in one namespace when `namespace` is set."""
    v1 = get_core_v1_api()

    page = pagination_args(limit, continue_token)

    if namespace:
        services = v1.list_namespaced_service(namespace, **page)
    else:
        services = v1.list_service_for_all_namespaces(**page)

    set_continue_header(response, services)

    result = []

    for service in services.items:
        result.append(
            ServiceResponse(
                name=service.metadata.name,
                namespace=service.metadata.namespace,
                type=service.spec.type,
                cluster_ip=service.spec.cluster_ip,
                external_ip=None,
                ports=[
                    port.port
                    for port in (service.spec.ports or [])
                ]
            )
        )

    logger.info("Successfully retrieved %d services", len(result))

    return result
