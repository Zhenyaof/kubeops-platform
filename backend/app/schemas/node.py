from pydantic import BaseModel, ConfigDict


class NodeResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "name": "worker-01",
                    "status": "Ready",
                    "roles": [
                        "worker"
                    ],
                    "internal_ip": "192.168.1.10",
                    "kubelet_version": "v1.31.2"
                }
            ]
        }
    )

    name: str
    status: str
    roles: list[str]
    internal_ip: str | None = None
    kubelet_version: str | None = None