from datetime import datetime

from pydantic import BaseModel, ConfigDict


class EventResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "namespace": "kubeops",
                    "type": "Warning",
                    "reason": "BackOff",
                    "message": "Back-off restarting failed container app in pod web-7d9f",
                    "object_kind": "Pod",
                    "object_name": "web-7d9f",
                    "count": 12,
                    "first_seen": "2026-11-01T12:01:00Z",
                    "last_seen": "2026-11-01T12:20:00Z"
                }
            ]
        }
    )

    namespace: str | None = None
    type: str | None = None
    reason: str | None = None
    message: str | None = None
    object_kind: str | None = None
    object_name: str | None = None
    count: int = 1
    first_seen: datetime | None = None
    last_seen: datetime | None = None
