import json
import logging
import re
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone

from fastapi import FastAPI, Request

from app.core.errors import handle_unexpected_error


logger = logging.getLogger("app.access")

REQUEST_ID_HEADER = "X-Request-ID"

# A client may send its own request ID, as long as it is short and safe to log
VALID_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,128}")

# Probes and Prometheus call these every few seconds, so their access logs
# are only written at DEBUG level
QUIET_PATHS = {"/health", "/ready", "/metrics"}

# Set per request; contextvars are copied into the worker threads that run
# the sync endpoints, so every log line of a request gets the same ID
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

# Fields that every LogRecord has; anything else was passed with extra=
STANDARD_FIELDS = set(vars(logging.makeLogRecord({}))) | {"message", "asctime"}


class RequestIdFilter(logging.Filter):
    def filter(self, record):
        record.request_id = request_id_var.get()
        return True


class JsonFormatter(logging.Formatter):
    # One JSON object per line, so Loki can filter on any field
    def format(self, record):
        entry = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        for key, value in vars(record).items():
            if key not in STANDARD_FIELDS and value is not None:
                entry[key] = value

        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)

        return json.dumps(entry, default=str)


TEXT_FORMAT = "%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s"


def configure_logging(level: str, log_format: str):
    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(RequestIdFilter())

    if log_format == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter(TEXT_FORMAT))

    app_logger = logging.getLogger("app")
    app_logger.handlers = [handler]
    app_logger.setLevel(level)
    # Our handler writes the line; don't print it again through the root logger
    app_logger.propagate = False


def get_request_id(request: Request):
    incoming = request.headers.get(REQUEST_ID_HEADER)

    # fullmatch: the whole value must match, e.g. no trailing newline
    if incoming and VALID_REQUEST_ID.fullmatch(incoming):
        return incoming

    return uuid.uuid4().hex


def add_request_logging(app: FastAPI):
    @app.middleware("http")
    async def log_request(request: Request, call_next):
        request_id = get_request_id(request)
        token = request_id_var.set(request_id)
        start = time.perf_counter()
        status = 500

        try:
            try:
                response = await call_next(request)
            except Exception as exc:
                # Handle unexpected errors here, while the request ID is still
                # set, so the exception log and the 500 response both carry it
                response = await handle_unexpected_error(request, exc)

            status = response.status_code
            response.headers[REQUEST_ID_HEADER] = request_id
            return response
        finally:
            path = request.url.path
            level = logging.DEBUG if path in QUIET_PATHS else logging.INFO

            logger.log(
                level,
                "%s %s %s",
                request.method,
                path,
                status,
                extra={
                    "method": request.method,
                    "path": path,
                    "status": status,
                    "duration_ms": round((time.perf_counter() - start) * 1000, 1),
                    "client": request.client.host if request.client else None,
                }
            )

            request_id_var.reset(token)
