from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class MeetingRead(BaseModel):
    id: str
    filename: str
    content_type: str | None
    file_size: int
    status: str
    diarization_status: str
    duration_seconds: float | None
    error_message: str | None
    has_transcript: bool = False
    has_analysis: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TranscriptRead(BaseModel):
    meeting_id: str
    segments: list[dict[str, Any]]


class AnalysisRead(BaseModel):
    meeting_id: str
    analysis: dict[str, Any]
