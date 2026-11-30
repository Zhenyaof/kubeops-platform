from pydantic import BaseModel


class PodLogResponse(BaseModel):
    pod: str
    namespace: str
    container: str
    previous: bool = False
    tail_lines: int
    logs: str = ""
