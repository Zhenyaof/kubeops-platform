from pydantic import BaseModel


class NodeResponse(BaseModel):
    name: str
    status: str
    roles: list[str]
    internal_ip: str | None = None
    kubelet_version: str | None = None