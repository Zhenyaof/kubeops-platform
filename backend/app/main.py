
import logging

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

from app.api.routes.services import router as services_router
from app.api.routes.pods import router as pods_router
from app.api.routes.nodes import router as nodes_router
from app.api.routes.health import router as health_router
from app.api.routes.deployments import router as deployments_router
from app.api.routes.namespaces import router as namespaces_router
from app.api.routes.pod_logs import router as pod_logs_router
from app.api.routes.events import router as events_router

from app.core.config import settings
from app.core.errors import register_exception_handlers

logging.getLogger("app").setLevel(settings.log_level)

OPENAPI_TAGS = [
    {"name": "Health", "description": "Liveness and readiness probes"},
    {"name": "Pods", "description": "Pods and their containers"},
    {"name": "Pod Logs", "description": "Container logs, read from the kubelet"},
    {"name": "Nodes", "description": "Cluster nodes"},
    {"name": "Services", "description": "Kubernetes Services"},
    {"name": "Deployments", "description": "Deployments and rollout status"},
    {"name": "Namespaces", "description": "Namespaces"},
    {"name": "Events", "description": "Kubernetes Events"},
]

app = FastAPI(
    title=settings.project_name,
    description=settings.project_description,
    version=settings.version,
    openapi_tags=OPENAPI_TAGS,
    telemetry={"logs": False},
)

register_exception_handlers(app)

app.include_router(health_router)
app.include_router(pods_router)
app.include_router(nodes_router)
app.include_router(services_router)
app.include_router(deployments_router)
app.include_router(namespaces_router)
app.include_router(pod_logs_router)
app.include_router(events_router)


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
