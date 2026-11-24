from pydantic import BaseModel


class PodResponse(BaseModel):
    name: str
    namespace: str
    status: str | None = None
    node: str | None = None
    pod_ip: str | None = None
    ready_containers: int = 0
    total_containers: int = 0
    restart_count: int = 0