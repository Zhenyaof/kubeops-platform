from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PodResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "name": "web-7d9f",
                    "namespace": "default",
                    "status": "Running",
                    "node": "worker-01",
                    "pod_ip": "10.244.0.5",
                    "ready_containers": 1,
                    "total_containers": 1,
                    "restart_count": 0
                }
            ]
        }
    )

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
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "name": "web-7d9f",
                    "namespace": "default",
                    "status": "Running",
                    "node": "worker-01",
                    "pod_ip": "10.244.0.5",
                    "ready_containers": 0,
                    "total_containers": 1,
                    "restart_count": 5,
                    "start_time": "2026-11-01T12:00:00Z",
                    "conditions": [
                        {
                            "type": "Ready",
                            "status": "False",
                            "reason": "ContainersNotReady",
                            "message": "containers with unready status: [app]",
                            "last_transition_time": "2026-11-01T12:05:00Z"
                        }
                    ],
                    "containers": [
                        {
                            "name": "app",
                            "image": "example/app:1.0",
                            "ready": False,
                            "restart_count": 5,
                            "state": "waiting",
                            "state_reason": "CrashLoopBackOff",
                            "state_message": "back-off 5m0s restarting failed container",
                            "last_termination_reason": "OOMKilled",
                            "last_termination_exit_code": 137
                        }
                    ]
                }
            ]
        }
    )

    start_time: datetime | None = None
    conditions: list[PodCondition] = Field(default_factory=list)
    containers: list[ContainerDetail] = Field(default_factory=list)
