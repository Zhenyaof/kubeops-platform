import io
import json
import logging
import re
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import namespaces
from app.core.request_logging import (
    JsonFormatter,
    RequestIdFilter,
    configure_logging,
    get_request_id,
    request_id_var,
)

client = TestClient(app)
safe_client = TestClient(app, raise_server_exceptions=False)

URL = "/api/v1/cluster/namespaces"


class ListHandler(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.DEBUG)
        self.records = []
        self.addFilter(RequestIdFilter())

    def emit(self, record):
        self.records.append(record)


@pytest.fixture
def logs():
    # The "app" logger does not propagate to the root logger, so attach a
    # handler to it directly
    app_logger = logging.getLogger("app")
    handler = ListHandler()
    old_level = app_logger.level
    app_logger.addHandler(handler)
    app_logger.setLevel(logging.DEBUG)

    yield handler.records

    app_logger.removeHandler(handler)
    app_logger.setLevel(old_level)


@pytest.fixture
def cluster(monkeypatch):
    api = MagicMock()
    api.list_namespace.return_value = SimpleNamespace(items=[])
    monkeypatch.setattr(namespaces, "get_core_v1_api", lambda: api)

    return api


def access_records(records):
    return [record for record in records if record.name == "app.access"]


# Request IDs

def test_response_has_generated_request_id(cluster):
    response = client.get(URL)

    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["X-Request-ID"])


def test_each_request_gets_a_new_id(cluster):
    first = client.get(URL).headers["X-Request-ID"]
    second = client.get(URL).headers["X-Request-ID"]

    assert first != second


def test_incoming_request_id_is_kept(cluster):
    response = client.get(URL, headers={"X-Request-ID": "dashboard-123.abc_9"})

    assert response.headers["X-Request-ID"] == "dashboard-123.abc_9"


@pytest.mark.parametrize("bad_id", [
    "has spaces",
    "new\nline",
    "a" * 129,
    "<script>",
])
def test_unsafe_incoming_request_id_is_replaced(cluster, bad_id):
    response = client.get(URL, headers={"X-Request-ID": bad_id})

    assert response.headers["X-Request-ID"] != bad_id
    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["X-Request-ID"])


def test_request_id_is_cleared_after_request(cluster):
    client.get(URL)

    assert request_id_var.get() is None


# Access logs

def test_access_log_fields(logs, cluster):
    response = client.get(URL, headers={"X-Request-ID": "req-1"})

    [record] = access_records(logs)

    assert record.levelno == logging.INFO
    assert record.getMessage() == f"GET {URL} 200"
    assert record.method == "GET"
    assert record.path == URL
    assert record.status == 200
    assert record.duration_ms >= 0
    assert record.request_id == "req-1" == response.headers["X-Request-ID"]


def test_route_logs_share_the_request_id(logs, cluster):
    client.get(URL, headers={"X-Request-ID": "req-2"})

    # The endpoint runs in a worker thread and logs "Successfully retrieved"
    route_records = [r for r in logs if r.name == "app.api.routes.namespaces"]

    assert route_records
    assert all(record.request_id == "req-2" for record in logs)


def test_error_responses_are_logged_with_status(logs, cluster):
    client.get("/api/v1/cluster/pods", params={"namespace": "Bad_Name"})

    [record] = access_records(logs)

    assert record.status == 422


def test_unexpected_error_is_logged_as_500(logs, cluster):
    cluster.list_namespace.return_value = SimpleNamespace(
        items=[SimpleNamespace(metadata=None, status=None)]
    )

    response = safe_client.get(URL)

    assert response.status_code == 500
    assert access_records(logs)[-1].status == 500


@pytest.mark.parametrize("path", ["/health", "/metrics"])
def test_probe_requests_are_logged_at_debug(logs, path):
    client.get(path)

    [record] = access_records(logs)

    assert record.levelno == logging.DEBUG


# Formatters

def make_record(**extra):
    record = logging.LogRecord(
        name="app.test",
        level=logging.WARNING,
        pathname=__file__,
        lineno=1,
        msg="Something %s",
        args=("happened",),
        exc_info=None
    )

    for key, value in extra.items():
        setattr(record, key, value)

    return record


def test_json_formatter_writes_one_json_object():
    record = make_record(request_id="req-3", status=503, client=None)

    entry = json.loads(JsonFormatter().format(record))

    assert entry["level"] == "WARNING"
    assert entry["logger"] == "app.test"
    assert entry["message"] == "Something happened"
    assert entry["request_id"] == "req-3"
    assert entry["status"] == 503
    assert "client" not in entry
    assert entry["timestamp"].endswith("+00:00")


def test_json_formatter_includes_exceptions():
    try:
        raise RuntimeError("boom")
    except RuntimeError:
        record = make_record()
        record.exc_info = sys.exc_info()

    entry = json.loads(JsonFormatter().format(record))

    assert "RuntimeError: boom" in entry["exception"]


@pytest.mark.parametrize("log_format, formatter_type", [
    ("json", JsonFormatter),
    ("text", logging.Formatter),
])
def test_configure_logging(log_format, formatter_type):
    app_logger = logging.getLogger("app")
    old_handlers, old_level = app_logger.handlers, app_logger.level

    try:
        configure_logging("WARNING", log_format)

        [handler] = app_logger.handlers
        assert type(handler.formatter) is formatter_type
        assert app_logger.level == logging.WARNING
        assert app_logger.propagate is False
    finally:
        app_logger.handlers = old_handlers
        app_logger.setLevel(old_level)


def test_text_format_includes_request_id():
    app_logger = logging.getLogger("app")
    old_handlers, old_level = app_logger.handlers, app_logger.level

    try:
        configure_logging("INFO", "text")
        [handler] = app_logger.handlers
        record = make_record()

        token = request_id_var.set("req-4")
        try:
            handler.filter(record)
        finally:
            request_id_var.reset(token)

        assert "[req-4] app.test: Something happened" in handler.format(record)
    finally:
        app_logger.handlers = old_handlers
        app_logger.setLevel(old_level)


# Unexpected errors (integration: real app, real formatter)

def break_namespaces(cluster):
    # A Namespace without metadata makes the endpoint crash with AttributeError
    cluster.list_namespace.return_value = SimpleNamespace(
        items=[SimpleNamespace(metadata=None, status=None)]
    )


def test_unexpected_500_returns_request_id(cluster):
    break_namespaces(cluster)

    response = client.get(URL, headers={"X-Request-ID": "crash-1"})

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert response.headers["X-Request-ID"] == "crash-1"


def test_unexpected_500_gets_generated_request_id(cluster):
    break_namespaces(cluster)

    response = client.get(URL)

    assert response.status_code == 500
    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["X-Request-ID"])


def test_unexpected_error_writes_json_exception_log(cluster):
    # Same handler setup as production: JSON formatter + request ID filter
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.addFilter(RequestIdFilter())
    handler.setFormatter(JsonFormatter())

    app_logger = logging.getLogger("app")
    old_level = app_logger.level
    app_logger.addHandler(handler)
    app_logger.setLevel(logging.INFO)

    try:
        break_namespaces(cluster)
        response = client.get(URL)
    finally:
        app_logger.removeHandler(handler)
        app_logger.setLevel(old_level)

    request_id = response.headers["X-Request-ID"]
    lines = [json.loads(line) for line in stream.getvalue().splitlines()]

    [error] = [line for line in lines if line["level"] == "ERROR"]
    assert error["logger"] == "app.core.errors"
    assert error["message"] == f"Unexpected error while handling GET {URL}"
    assert "AttributeError" in error["exception"]
    assert error["request_id"] == request_id

    [access] = [line for line in lines if line["logger"] == "app.access"]
    assert access["status"] == 500
    assert access["request_id"] == request_id


@pytest.mark.parametrize("request_id", [
    "valid-id\n",        # trailing newline passed the old regex with match()
    "valid-id\r",
])
def test_request_id_must_fully_match(request_id):
    request = SimpleNamespace(headers={"X-Request-ID": request_id})

    assert get_request_id(request) != request_id
