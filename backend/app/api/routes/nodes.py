import logging

from fastapi import APIRouter, Response

from app.api.pagination import pagination_args, set_continue_header
from app.api.params import ContinueQuery, LimitQuery
from app.api.responses import CLUSTER_ERRORS, error_responses
from app.services.kubernetes_service import get_core_v1_api
from app.schemas.node import NodeResponse


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cluster",
    tags=["Nodes"]
)


@router.get(
    "/nodes",
    response_model=list[NodeResponse],
    summary="List Nodes",
    responses=error_responses(410, *CLUSTER_ERRORS)
)
def get_nodes(
    response: Response,
    limit: LimitQuery = None,
    continue_token: ContinueQuery = None
):
    """All Nodes with Ready status, roles, internal IP and kubelet version."""
    v1 = get_core_v1_api()

    nodes = v1.list_node(**pagination_args(limit, continue_token))

    set_continue_header(response, nodes)

    result = []

    for node in nodes.items:
        node_status = "Unknown"

        for condition in node.status.conditions or []:
            if condition.type == "Ready":
                if condition.status == "True":
                    node_status = "Ready"
                elif condition.status == "False":
                    node_status = "NotReady"
                else:
                    node_status = "Unknown"

                break

        roles = [
            label.replace("node-role.kubernetes.io/", "")
            for label in (node.metadata.labels or {})
            if label.startswith("node-role.kubernetes.io/")
        ]

        internal_ip = None

        for address in node.status.addresses or []:
            if address.type == "InternalIP":
                internal_ip = address.address
                break

        result.append(
            NodeResponse(
                name=node.metadata.name,
                status=node_status,
                roles=roles,
                internal_ip=internal_ip,
                # node_info is empty until the kubelet first reports in
                kubelet_version=(
                    node.status.node_info.kubelet_version
                    if node.status.node_info else None
                )
            )
        )

    logger.info("Successfully retrieved %d nodes", len(result))

    return result
