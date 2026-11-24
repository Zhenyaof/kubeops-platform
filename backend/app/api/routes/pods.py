
import logging

from fastapi import APIRouter, HTTPException
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import HTTPError

from app.services.kubernetes_service import get_core_v1_api
from app.schemas.pod import PodResponse


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cluster",
    tags=["Pods"]
)


@router.get("/pods", response_model=list[PodResponse])
def get_pods():
    try:
        v1 = get_core_v1_api()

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
            logger.warning("Access forbidden when listing pods")
            raise HTTPException(
                status_code=403,
                detail="You don't have permission to access pods"
            )

        logger.error(
            "Kubernetes API returned an error with status %s",
            e.status
        )
        raise HTTPException(
            status_code=500,
            detail="Kubernetes API error"
        )
