from pydantic import BaseModel, ConfigDict, Field


class ServiceResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "name": "kubeops-backend",
                    "namespace": "kubeops",
                    "type": "ClusterIP",
                    "cluster_ip": "10.96.120.15",
                    "external_ip": None,
                    "ports": [
                        8000
                    ]
                }
            ]
        }
    )

    name: str
    namespace: str
    type: str | None = None
    cluster_ip: str | None = None
    external_ip: str | None = None
    ports: list[int] = Field(default_factory=list)