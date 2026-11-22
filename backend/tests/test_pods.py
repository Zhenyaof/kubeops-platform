from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_pods_without_kubernetes_config():
    response = client.get("/api/v1/pods")

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Kubernetes configuration is missing or invalid"
    }