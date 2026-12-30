from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.queue import get_queue
from app.db.session import get_db
from app.models.meeting import Meeting
from app.schemas.meeting import AnalysisRead, MeetingRead, TranscriptRead
from app.services.meeting_service import (
    create_meeting,
    get_meeting,
    list_meetings,
    serialize_meeting,
)
from app.services.upload import ALLOWED_EXTENSIONS, stream_upload_to_disk
from app.workers.tasks import process_meeting

router = APIRouter(prefix="/meetings", tags=["meetings"])

__all__ = ["ALLOWED_EXTENSIONS", "router"]


def _schedule_processing(
    meeting: Meeting,
    db: Session,
    background_tasks: BackgroundTasks,
    settings: Any,
    *,
    is_retry: bool = False,
) -> Meeting:
    try:
        job_id = f"meeting-{meeting.id}"
        get_queue().enqueue(process_meeting, meeting.id, job_id=job_id)
        meeting.status = "queued"
        meeting.error_message = None
        db.commit()
        db.refresh(meeting)
    except Exception:
        use_direct_fallback = (
            getattr(settings, "direct_processing_fallback", False)
            and getattr(settings, "environment", "") == "development"
        )
        if use_direct_fallback:
            meeting.status = "queued"
            meeting.error_message = None
            db.commit()
            db.refresh(meeting)
            background_tasks.add_task(process_meeting, meeting.id)
        else:
            meeting.status = "uploaded"
            meeting.error_message = (
                "Queue unavailable; retry saved but not scheduled."
                if is_retry
                else "Queue unavailable; upload saved but not scheduled."
            )
            db.commit()
            db.refresh(meeting)
    return meeting


@router.post("/upload", response_model=MeetingRead, status_code=status.HTTP_201_CREATED)
async def upload_meeting(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    saved = await stream_upload_to_disk(
        request,
        upload_dir=settings.upload_dir,
        max_upload_bytes=settings.max_upload_bytes,
    )

    try:
        meeting = create_meeting(
            db,
            filename=saved.original_name,
            stored_path=str(saved.stored_path),
            meeting_id=saved.meeting_id,
            content_type=saved.content_type,
            file_size=saved.file_size,
        )
        meeting = _schedule_processing(meeting, db, background_tasks, settings)
        return serialize_meeting(meeting)
    except Exception:
        saved.stored_path.unlink(missing_ok=True)
        raise


@router.post("/{meeting_id}/retry", response_model=MeetingRead)
def retry_meeting(
    meeting_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    meeting = _find_meeting(meeting_id, db)
    if meeting.status in {"queued", "processing"}:
        raise HTTPException(409, "Meeting is already queued or processing.")
    if not Path(meeting.stored_path).is_file():
        raise HTTPException(409, "Stored recording file is missing and cannot be retried.")

    settings = get_settings()
    meeting.error_message = None
    meeting = _schedule_processing(meeting, db, background_tasks, settings, is_retry=True)
    return serialize_meeting(meeting)


@router.get("", response_model=list[MeetingRead])
def get_meetings(
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(422, "limit must be 1–100 and offset must be non-negative.")
    return [serialize_meeting(meeting) for meeting in list_meetings(db, limit=limit, offset=offset)]


def _find_meeting(meeting_id: str, db: Session) -> Meeting:
    meeting = get_meeting(db, meeting_id)
    if meeting is None:
        raise HTTPException(404, "Meeting not found.")
    return meeting


@router.get("/{meeting_id}", response_model=MeetingRead)
def get_meeting_by_id(meeting_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    return serialize_meeting(_find_meeting(meeting_id, db))


@router.get("/{meeting_id}/transcript", response_model=TranscriptRead)
def get_transcript(meeting_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    meeting = _find_meeting(meeting_id, db)
    if meeting.transcript_json is None:
        raise HTTPException(409, "Transcript is not available yet.")
    return {"meeting_id": meeting.id, "segments": meeting.transcript_json}


@router.get("/{meeting_id}/analysis", response_model=AnalysisRead)
def get_analysis(meeting_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    meeting = _find_meeting(meeting_id, db)
    if meeting.analysis_json is None:
        raise HTTPException(409, "Meeting analysis is not available yet.")
    return {"meeting_id": meeting.id, "analysis": meeting.analysis_json}
