from pydantic import BaseModel, ConfigDict


class PodLogResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "pod": "web-7d9f",
                    "namespace": "default",
                    "container": "app",
                    "previous": True,
                    "tail_lines": 50,
                    "logs": "Starting server...\nERROR: out of memory\n"
                }
            ]
        }
    )

    pod: str
    namespace: str
    container: str
    previous: bool = False
    tail_lines: int
    logs: str = ""
