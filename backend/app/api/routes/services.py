import logging

from fastapi import APIRouter, HTTPException
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import HTTPError

from app.services.kubernetes_service import get_core_v1_api
from app.schemas.service import ServiceResponse


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cluster",
    tags=["Services"]
)


@router.get("/services", response_model=list[ServiceResponse])
def get_services():
    try:
        v1 = get_core_v1_api()

        services = v1.list_service_for_all_namespaces()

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
            logger.warning("Access forbidden when listing services")
            raise HTTPException(
                status_code=403,
                detail="You don't have permission to access services"
            )

        logger.error(
            "Kubernetes API returned an error with status %s",
            e.status
        )
        raise HTTPException(
            status_code=500,
            detail="Kubernetes API error"
        )