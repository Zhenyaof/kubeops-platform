import json
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import HTTPError


logger = logging.getLogger(__name__)


def get_resource_name(request: Request):
    # Each router has one tag naming its resource, e.g. "Pods" -> "pods"
    route = request.scope.get("route")
    tags = getattr(route, "tags", None)

    if tags:
        return str(tags[0]).lower()

    return "this resource"


def get_kubernetes_message(exc: ApiException):
    # Kubernetes puts a readable reason in the "message" field of the body,
    # e.g. "previous terminated container "app" in pod "web" not found"
    try:
        message = json.loads(exc.body).get("message")
    except (TypeError, ValueError, AttributeError):
        message = None

    return message or "Invalid request to the Kubernetes API"


async def handle_config_error(request: Request, exc: ConfigException):
    logger.exception("Kubernetes configuration error", exc_info=exc)

    return JSONResponse(
        status_code=503,
        content={"detail": "Kubernetes configuration is missing or invalid"}
    )


async def handle_connection_error(request: Request, exc: HTTPError):
    logger.exception("Failed to connect to Kubernetes cluster", exc_info=exc)

    return JSONResponse(
        status_code=503,
        content={"detail": "Kubernetes cluster is unavailable"}
    )


async def handle_api_error(request: Request, exc: ApiException):
    resource = get_resource_name(request)

    if exc.status == 403:
        logger.warning("Access forbidden when listing %s", resource)

        return JSONResponse(
            status_code=403,
            content={
                "detail": f"You don't have permission to access {resource}"
            }
        )

    if exc.status == 400:
        logger.info("Kubernetes rejected the request: %s", request.url.path)

        return JSONResponse(
            status_code=400,
            content={"detail": get_kubernetes_message(exc)}
        )

    if exc.status == 404:
        logger.info("Kubernetes resource not found: %s", request.url.path)

        return JSONResponse(
            status_code=404,
            content={"detail": "Kubernetes resource not found"}
        )

    logger.error(
        "Kubernetes API returned an error with status %s",
        exc.status
    )

    return JSONResponse(
        status_code=500,
        content={"detail": "Kubernetes API error"}
    )


def register_exception_handlers(app: FastAPI):
    app.add_exception_handler(ConfigException, handle_config_error)
    app.add_exception_handler(HTTPError, handle_connection_error)
    app.add_exception_handler(ApiException, handle_api_error)
