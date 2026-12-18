import json
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import (
    HTTPError,
    MaxRetryError,
    NewConnectionError,
    TimeoutError
)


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


def get_retry_after(exc: ApiException):
    # Pass on the API server's Retry-After (seconds) when it is a number
    value = (exc.headers or {}).get("Retry-After", "")

    return value if str(value).isdigit() else "1"


async def handle_config_error(request: Request, exc: ConfigException):
    logger.exception("Kubernetes configuration error", exc_info=exc)

    return JSONResponse(
        status_code=503,
        content={"detail": "Kubernetes configuration is missing or invalid"}
    )


def is_timeout(exc: HTTPError):
    # After the retries run out, urllib3 wraps the error in MaxRetryError
    reason = exc.reason if isinstance(exc, MaxRetryError) else exc

    # urllib3 makes "connection refused" a subclass of the connect timeout
    # error for backwards compatibility, but it is not a timeout
    if isinstance(reason, NewConnectionError):
        return False

    return isinstance(reason, TimeoutError)


async def handle_connection_error(request: Request, exc: HTTPError):
    if is_timeout(exc):
        logger.error("Kubernetes API request timed out: %s", request.url.path)

        return JSONResponse(
            status_code=504,
            content={"detail": "Kubernetes API request timed out"}
        )

    logger.exception("Failed to connect to Kubernetes cluster", exc_info=exc)

    return JSONResponse(
        status_code=503,
        content={"detail": "Kubernetes cluster is unavailable"}
    )


async def handle_unexpected_error(request: Request, exc: Exception):
    # Last resort: log the details, return a generic JSON error
    logger.exception(
        "Unexpected error while handling %s %s",
        request.method,
        request.url.path,
        exc_info=exc
    )

    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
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

    if exc.status == 410:
        # The continue token is older than the API server keeps history for
        logger.info("Expired pagination token: %s", request.url.path)

        return JSONResponse(
            status_code=410,
            content={"detail": get_kubernetes_message(exc)}
        )

    if exc.status == 404:
        logger.info("Kubernetes resource not found: %s", request.url.path)

        return JSONResponse(
            status_code=404,
            content={"detail": "Kubernetes resource not found"}
        )

    if exc.status == 429:
        # API Priority and Fairness is throttling us; the client can retry
        retry_after = get_retry_after(exc)
        logger.warning("Kubernetes API is throttling requests: %s", request.url.path)

        return JSONResponse(
            status_code=503,
            content={"detail": "Kubernetes API is busy, try again later"},
            headers={"Retry-After": retry_after}
        )

    if exc.status == 401:
        # The ServiceAccount token was rejected, e.g. expired or revoked
        logger.error("Kubernetes API rejected the backend credentials")

        return JSONResponse(
            status_code=503,
            content={
                "detail": "Backend could not authenticate to the Kubernetes API"
            }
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
    app.add_exception_handler(Exception, handle_unexpected_error)
