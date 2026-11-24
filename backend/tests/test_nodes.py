
from types import SimpleNamespace

from fastapi.testclient import TestClient
from kubernetes.config.config_exception import ConfigException
from app.main import app
from app.api.routes import nodes


client = TestClient(app)


def test_nodes_without_kubernetes_config(monkeypatch):
    def mock_get_core_v1_api():
        raise ConfigException("Kubernetes config not found")

    monkeypatch.setattr(
        nodes,
        "get_core_v1_api",
        mock_get_core_v1_api
    )

    response = client.get("/api/v1/cluster/nodes")

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Kubernetes configuration is missing or invalid"
    }


def test_get_nodes_success(monkeypatch):
    fake_node = SimpleNamespace(
        metadata=SimpleNamespace(
            name="worker-01",
            labels={
                "node-role.kubernetes.io/worker": ""
            }
        ),
        status=SimpleNamespace(
            conditions=[
                SimpleNamespace(
                    type="Ready",
                    status="True"
                )
            ],
            addresses=[
                SimpleNamespace(
                    type="InternalIP",
                    address="192.168.1.10"
                )
            ],
            node_info=SimpleNamespace(
                kubelet_version="v1.30.0"
            )
        )
    )

    fake_client = SimpleNamespace(
        list_node=lambda: SimpleNamespace(
            items=[fake_node]
        )
    )

    monkeypatch.setattr(
        nodes,
        "get_core_v1_api",
        lambda: fake_client
    )

    response = client.get("/api/v1/cluster/nodes")

    assert response.status_code == 200

    assert response.json() == [
        {
            "name": "worker-01",
            "status": "Ready",
            "roles": ["worker"],
            "internal_ip": "192.168.1.10",
            "kubelet_version": "v1.30.0"
        }
    ]

def test_get_nodes_not_ready(monkeypatch):
    fake_node = SimpleNamespace(
        metadata=SimpleNamespace(
            name="worker-02",
            labels={
                "node-role.kubernetes.io/worker": ""
            }
        ),
        status=SimpleNamespace(
            conditions=[
                SimpleNamespace(
                    type="Ready",
                    status="False"
                )
            ],
            addresses=[],
            node_info=SimpleNamespace(
                kubelet_version="v1.30.0"
            )
        )
    )

    fake_client = SimpleNamespace(
        list_node=lambda: SimpleNamespace(
            items=[fake_node]
        )
    )

    monkeypatch.setattr(
        nodes,
        "get_core_v1_api",
        lambda: fake_client
    )

    response = client.get("/api/v1/cluster/nodes")

    assert response.status_code == 200

    data = response.json()[0]

    assert data["name"] == "worker-02"
    assert data["status"] == "NotReady"
    assert data["roles"] == ["worker"]
    assert data["internal_ip"] is None


def test_get_nodes_without_role(monkeypatch):
    fake_node = SimpleNamespace(
        metadata=SimpleNamespace(
            name="worker-03",
            labels={}
        ),
        status=SimpleNamespace(
            conditions=[
                SimpleNamespace(
                    type="Ready",
                    status="True"
                )
            ],
            addresses=[
                SimpleNamespace(
                    type="InternalIP",
                    address="192.168.1.20"
                )
            ],
            node_info=SimpleNamespace(
                kubelet_version="v1.30.0"
            )
        )
    )

    fake_client = SimpleNamespace(
        list_node=lambda: SimpleNamespace(
            items=[fake_node]
        )
    )

    monkeypatch.setattr(
        nodes,
        "get_core_v1_api",
        lambda: fake_client
    )

    response = client.get("/api/v1/cluster/nodes")

    assert response.status_code == 200

    data = response.json()[0]

    assert data["name"] == "worker-03"
    assert data["status"] == "Ready"
    assert data["roles"] == []
    assert data["internal_ip"] == "192.168.1.20"


