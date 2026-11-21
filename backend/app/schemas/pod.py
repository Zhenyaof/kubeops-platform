from pydantic import BaseModel


class PodResponse(BaseModel):
    name: str
    namespace: str
    status: str | None = None
    node: str | None = None
    pod_ip: str | None = None