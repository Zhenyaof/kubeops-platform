import logging

from fastapi import APIRouter, HTTPException
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import HTTPError

from app.services.kubernetes_service import get_core_v1_api
from app.schemas.node import NodeResponse


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cluster",
    tags=["Nodes"]
)


@router.get("/nodes", response_model=list[NodeResponse])
def get_nodes():
    try:
        v1 = get_core_v1_api()

        nodes = v1.list_node()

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
                    kubelet_version=node.status.node_info.kubelet_version
                )
            )

        logger.info("Successfully retrieved %d nodes", len(result))

        return result

    except ConfigException:
        logger.exception("Kubernetes configuration error")
        raise HTTPException(
            status_code=503,
            detail="Kubernetes configuration is missing or invalid"
        )

    except HTTPError:
        logger.exception("Failed to connect to Kubernetes cluster")
        raise HTTPException(
            status_code=503,
            detail="Kubernetes cluster is unavailable"
        )

    except ApiException as e:
        if e.status == 403:
            logger.warning("Access forbidden when listing nodes")
            raise HTTPException(
                status_code=403,
                detail="You don't have permission to access nodes"
            )

        logger.error(
            "Kubernetes API returned an error with status %s",
            e.status
        )
        raise HTTPException(
            status_code=500,
            detail="Kubernetes API error"
        )
