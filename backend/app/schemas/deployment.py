from typing import Literal

from pydantic import BaseModel, ConfigDict


class DeploymentResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "name": "kubeops-backend",
                    "namespace": "kubeops",
                    "desired_replicas": 3,
                    "ready_replicas": 2,
                    "available_replicas": 2,
                    "updated_replicas": 1,
                    "rollout_status": "progressing"
                }
            ]
        }
    )

    name: str
    namespace: str
    desired_replicas: int = 0
    ready_replicas: int = 0
    available_replicas: int = 0
    updated_replicas: int = 0
    rollout_status: Literal["complete", "progressing", "failed"]
