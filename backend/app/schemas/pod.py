from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class PodResponse(BaseModel):
    name: str
    namespace: str
    status: str | None = None
    node: str | None = None
    pod_ip: str | None = None
    ready_containers: int = 0
    total_containers: int = 0
    restart_count: int = 0


class PodCondition(BaseModel):
    type: str
    status: str
    reason: str | None = None
    message: str | None = None
    last_transition_time: datetime | None = None


class ContainerDetail(BaseModel):
    name: str
    image: str | None = None
    ready: bool = False
    restart_count: int = 0
    state: Literal["running", "waiting", "terminated", "unknown"] = "unknown"
    state_reason: str | None = None
    state_message: str | None = None
    last_termination_reason: str | None = None
    last_termination_exit_code: int | None = None


class PodDetailResponse(PodResponse):
    start_time: datetime | None = None
    conditions: list[PodCondition] = Field(default_factory=list)
    containers: list[ContainerDetail] = Field(default_factory=list)
