from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_metrics_endpoint_exposes_http_metrics():
    health = client.get("/health")
    assert health.status_code == 200

    response = client.get("/metrics")

    assert response.status_code == 200
    assert "http_requests_total" in response.text
    assert "http_request_duration_seconds" in response.text


def test_metrics_endpoint_is_not_instrumented():
    client.get("/health")

    response = client.get("/metrics")

    assert response.status_code == 200
    assert 'handler="/metrics"' not in response.text
