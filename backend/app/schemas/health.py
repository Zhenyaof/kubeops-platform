from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {"status": "healthy", "message": "KubeOps Backend is running"}
            ]
        }
    )

    status: str
    message: str


class ReadyResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"status": "ready", "kubernetes_version": "v1.31.2"}]
        }
    )

    status: str
    kubernetes_version: str | None = None


class NotReadyResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "status": "not ready",
                    "detail": "Kubernetes API is not reachable"
                }
            ]
        }
    )

    status: str
    detail: str
