from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NamespaceResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "name": "kubeops",
                    "status": "Active",
                    "created_at": "2026-11-01T12:00:00Z"
                }
            ]
        }
    )

    name: str
    status: str | None = None
    created_at: datetime | None = None
