from datetime import datetime

from pydantic import BaseModel


class EventResponse(BaseModel):
    namespace: str | None = None
    type: str | None = None
    reason: str | None = None
    message: str | None = None
    object_kind: str | None = None
    object_name: str | None = None
    count: int = 1
    first_seen: datetime | None = None
    last_seen: datetime | None = None
