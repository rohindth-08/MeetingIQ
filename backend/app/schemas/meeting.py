from datetime import datetime

from pydantic import BaseModel, ConfigDict


class MeetingRead(BaseModel):
    id: str
    filename: str
    content_type: str | None
    file_size: int
    status: str
    duration_seconds: float | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
