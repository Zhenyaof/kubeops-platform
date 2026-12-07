import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.services.kubernetes_service import get_version_api


logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check():
    # Liveness: the process is up. Does not call Kubernetes on purpose, so a
    # cluster outage does not make Kubernetes restart the backend.
    return {
        "status": "healthy",
        "message": "KubeOps Backend is running"
    }


@router.get(
    "/ready",
    responses={503: {"description": "The Kubernetes API is not reachable"}}
)
def readiness_check():
    # Readiness: the backend can reach the Kubernetes API server
    try:
        version = get_version_api().get_code(
            _request_timeout=get_settings().readiness_timeout
        )
    except Exception as exc:
        logger.warning("Readiness check failed: %s", type(exc).__name__)

        return JSONResponse(
            status_code=503,
            content={
                "status": "not ready",
                "detail": "Kubernetes API is not reachable"
            }
        )

    return {
        "status": "ready",
        "kubernetes_version": version.git_version
    }
