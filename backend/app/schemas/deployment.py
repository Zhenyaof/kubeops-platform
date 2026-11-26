from typing import Literal

from pydantic import BaseModel


class DeploymentResponse(BaseModel):
    name: str
    namespace: str
    desired_replicas: int = 0
    ready_replicas: int = 0
    available_replicas: int = 0
    updated_replicas: int = 0
    rollout_status: Literal["complete", "progressing", "failed"]
