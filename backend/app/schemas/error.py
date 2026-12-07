from pydantic import BaseModel, ConfigDict


class ErrorResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"detail": "Kubernetes cluster is unavailable"}]
        }
    )

    detail: str
