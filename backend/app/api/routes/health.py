import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.schemas.health import HealthResponse, NotReadyResponse, ReadyResponse
from app.services.kubernetes_service import get_version_api


logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Liveness check"
)
def health_check():
    """Returns 200 while the backend process is running. Use it as the
    liveness probe."""
    # Liveness: the process is up. Does not call Kubernetes on purpose, so a
    # cluster outage does not make Kubernetes restart the backend.
    return {
        "status": "healthy",
        "message": "KubeOps Backend is running"
    }


@router.get(
    "/ready",
    response_model=ReadyResponse,
    summary="Readiness check",
    responses={
        503: {
            "model": NotReadyResponse,
            "description": "The Kubernetes API is not reachable"
        }
    }
)
def readiness_check():
    """Returns 200 when the backend can reach the Kubernetes API, 503
    otherwise. Use it as the readiness probe."""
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
