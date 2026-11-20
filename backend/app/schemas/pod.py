from pydantic import BaseModel


class PodResponse(BaseModel):
    name: str
    namespace: str
    status: str
    node: str | None = None
    pod_ip: str | None = None