from pydantic import BaseModel, Field


class ServiceResponse(BaseModel):
    name: str
    namespace: str
    type: str | None = None
    cluster_ip: str | None = None
    external_ip: str | None = None
    ports: list[int] = Field(default_factory=list)