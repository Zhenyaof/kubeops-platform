from datetime import datetime

from pydantic import BaseModel


class NamespaceResponse(BaseModel):
    name: str
    status: str | None = None
    created_at: datetime | None = None
