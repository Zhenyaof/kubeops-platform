import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

SCHEMA = client.get("/openapi.json").json()

CLUSTER_ENDPOINTS = [
    path for path in SCHEMA["paths"] if path.startswith("/api/v1/cluster")
]


def resolve(schema):
    # Follow "$ref" and list wrappers down to the component schema
    if "items" in schema:
        schema = schema["items"]

    name = schema["$ref"].split("/")[-1]

    return SCHEMA["components"]["schemas"][name]


def test_all_cluster_endpoints_are_documented():
    assert sorted(CLUSTER_ENDPOINTS) == [
        "/api/v1/cluster/deployments",
        "/api/v1/cluster/events",
        "/api/v1/cluster/metrics/nodes",
        "/api/v1/cluster/metrics/pods",
        "/api/v1/cluster/namespaces",
        "/api/v1/cluster/nodes",
        "/api/v1/cluster/pods",
        "/api/v1/cluster/pods/{namespace}/{pod_name}",
        "/api/v1/cluster/pods/{namespace}/{pod_name}/logs",
        "/api/v1/cluster/services",
    ]


@pytest.mark.parametrize("path", CLUSTER_ENDPOINTS)
def test_endpoint_has_summary_and_description(path):
    operation = SCHEMA["paths"][path]["get"]

    assert operation.get("summary")
    assert operation.get("description")


@pytest.mark.parametrize("path", CLUSTER_ENDPOINTS)
def test_endpoint_documents_cluster_errors(path):
    responses = SCHEMA["paths"][path]["get"]["responses"]

    for code in ("403", "500", "503", "504"):
        assert code in responses, f"{path} does not document {code}"
        example = responses[code]["content"]["application/json"]["example"]
        assert example["detail"]


@pytest.mark.parametrize("path", CLUSTER_ENDPOINTS)
def test_success_response_has_example(path):
    response = SCHEMA["paths"][path]["get"]["responses"]["200"]
    schema = resolve(response["content"]["application/json"]["schema"])

    assert schema.get("examples"), f"{path} has no response example"


def test_single_resource_endpoints_document_404():
    for path in (
        "/api/v1/cluster/pods/{namespace}/{pod_name}",
        "/api/v1/cluster/pods/{namespace}/{pod_name}/logs",
    ):
        assert "404" in SCHEMA["paths"][path]["get"]["responses"]


def test_logs_endpoint_documents_400():
    path = "/api/v1/cluster/pods/{namespace}/{pod_name}/logs"

    assert "400" in SCHEMA["paths"][path]["get"]["responses"]


def test_readiness_documents_503():
    responses = SCHEMA["paths"]["/ready"]["get"]["responses"]

    assert "200" in responses
    assert "503" in responses


def test_error_schema_is_shared():
    assert SCHEMA["components"]["schemas"]["ErrorResponse"]["properties"] == {
        "detail": {"title": "Detail", "type": "string"}
    }
