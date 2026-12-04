
from fastapi import FastAPI

from app.api.routes.services import router as services_router
from app.api.routes.pods import router as pods_router
from app.api.routes.nodes import router as nodes_router
from app.api.routes.health import router as health_router
from app.api.routes.deployments import router as deployments_router
from app.api.routes.namespaces import router as namespaces_router
from app.api.routes.pod_logs import router as pod_logs_router
from app.api.routes.events import router as events_router

from app.core.config import (
    PROJECT_NAME,
    PROJECT_DESCRIPTION,
    VERSION,
)
from app.core.errors import register_exception_handlers

app = FastAPI(
    title=PROJECT_NAME,
    description=PROJECT_DESCRIPTION,
    version=VERSION,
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
