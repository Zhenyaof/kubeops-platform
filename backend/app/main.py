
import logging

from fastapi import Depends, FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

from app.api.routes.services import router as services_router
from app.api.routes.pods import router as pods_router
from app.api.routes.nodes import router as nodes_router
from app.api.routes.health import router as health_router
from app.api.routes.deployments import router as deployments_router
from app.api.routes.namespaces import router as namespaces_router
from app.api.routes.pod_logs import router as pod_logs_router
from app.api.routes.events import router as events_router
from app.api.routes.metrics import router as metrics_router

from app.api.responses import error_responses
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.request_logging import add_request_logging, configure_logging
from app.core.security import add_cors, require_api_key

configure_logging(settings.log_level, settings.log_format)
logger = logging.getLogger("app.main")

OPENAPI_TAGS = [
    {"name": "Health", "description": "Liveness and readiness probes"},
    {"name": "Pods", "description": "Pods and their containers"},
    {"name": "Pod Logs", "description": "Container logs, read from the kubelet"},
    {"name": "Nodes", "description": "Cluster nodes"},
    {"name": "Services", "description": "Kubernetes Services"},
    {"name": "Deployments", "description": "Deployments and rollout status"},
    {"name": "Namespaces", "description": "Namespaces"},
    {"name": "Events", "description": "Kubernetes Events"},
    {"name": "Metrics", "description": "CPU and memory usage from metrics-server"},
]

app = FastAPI(
    title=settings.project_name,
    description=settings.project_description,
    version=settings.version,
    openapi_tags=OPENAPI_TAGS,
    telemetry={"logs": False},
)

register_exception_handlers(app)
add_cors(app, settings)
# Added last, so it runs first and every log line of a request has its ID
add_request_logging(app)

if not settings.auth_enabled:
    logger.warning(
        "API authentication is disabled. Set KUBEOPS_AUTH_ENABLED=true "
        "and KUBEOPS_API_KEYS outside local development."
    )

# Health checks stay open for Kubernetes probes and monitoring
app.include_router(health_router)

# Everything under /api/v1/cluster needs an API key when auth is enabled
CLUSTER_ROUTERS = [
    pods_router,
    nodes_router,
    services_router,
    deployments_router,
    namespaces_router,
    pod_logs_router,
    events_router,
    metrics_router,
]

for router in CLUSTER_ROUTERS:
    app.include_router(
        router,
        dependencies=[Depends(require_api_key)],
        responses=error_responses(401)
    )


# Prometheus HTTP request metrics.
instrumentator = Instrumentator(
    should_group_status_codes=True,
    excluded_handlers=["/metrics"],
)

instrumentator.instrument(app).expose(
    app,
    endpoint="/metrics",
    include_in_schema=False,
)
