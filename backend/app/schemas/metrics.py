from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ContainerUsage(BaseModel):
    name: str
    cpu_millicores: int = 0
    memory_bytes: int = 0


class PodMetricsResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "name": "web-7d9f",
                    "namespace": "kubeops",
                    "cpu_millicores": 12,
                    "memory_bytes": 85983232,
                    "containers": [
                        {
                            "name": "app",
                            "cpu_millicores": 12,
                            "memory_bytes": 85983232
                        }
                    ],
                    "timestamp": "2026-12-13T10:00:00Z",
                    "window": "15.008s"
                }
            ]
        }
    )

    name: str
    namespace: str
    cpu_millicores: int = 0
    memory_bytes: int = 0
    containers: list[ContainerUsage] = Field(default_factory=list)
    timestamp: datetime | None = None
    window: str | None = None


class NodeMetricsResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "name": "worker-01",
                    "cpu_millicores": 350,
                    "memory_bytes": 2147483648,
                    "cpu_allocatable_millicores": 4000,
                    "memory_allocatable_bytes": 8330240000,
                    "cpu_percent": 8.8,
                    "memory_percent": 25.8,
                    "timestamp": "2026-12-13T10:00:00Z",
                    "window": "20.04s"
                }
            ]
        }
    )

    name: str
    cpu_millicores: int = 0
    memory_bytes: int = 0
    cpu_allocatable_millicores: int | None = None
    memory_allocatable_bytes: int | None = None
    cpu_percent: float | None = None
    memory_percent: float | None = None
    timestamp: datetime | None = None
    window: str | None = None
