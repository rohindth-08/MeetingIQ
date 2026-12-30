from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.queue import get_queue
from app.db.session import get_db
from app.models.meeting import Meeting
from app.schemas.meeting import AnalysisRead, MeetingRead, TranscriptRead
from app.services.meeting_service import create_meeting, get_meeting, list_meetings
from app.workers.tasks import process_meeting

router = APIRouter(prefix="/meetings", tags=["meetings"])
ALLOWED_EXTENSIONS = {".wav", ".mp3", ".m4a", ".mp4", ".mpeg", ".mpga", ".webm", ".ogg"}
CHUNK_SIZE = 1024 * 1024


@router.post("/upload", response_model=MeetingRead, status_code=status.HTTP_201_CREATED)
def upload_meeting(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> Meeting:
    settings = get_settings()
    original_name = Path(file.filename or "recording").name
    extension = Path(original_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(415, "Unsupported recording format.")

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    meeting_id = str(uuid4())
    destination = settings.upload_dir / f"{meeting_id}{extension}"
    total_size = 0

    try:
        with destination.open("xb") as output:
            while chunk := file.file.read(CHUNK_SIZE):
                total_size += len(chunk)
                if total_size > settings.max_upload_bytes:
                    raise HTTPException(413, "Recording exceeds the configured upload size limit.")
                output.write(chunk)

        if total_size == 0:
            raise HTTPException(400, "The uploaded recording is empty.")

        meeting = create_meeting(
            db,
            filename=original_name[:255],
            stored_path=str(destination),
            meeting_id=meeting_id,
            content_type=file.content_type,
            file_size=total_size,
        )
        try:
            get_queue().enqueue(process_meeting, meeting.id, job_id=f"meeting-{meeting.id}")
            meeting.status = "queued"
            db.commit()
            db.refresh(meeting)
        except Exception:
            meeting.status = "uploaded"
            meeting.error_message = "Queue unavailable; upload saved but not scheduled."
            db.commit()
            db.refresh(meeting)
        return meeting
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        file.file.close()


@router.get("", response_model=list[MeetingRead])
def get_meetings(
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> list[Meeting]:
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(422, "limit must be 1–100 and offset must be non-negative.")
    return list_meetings(db, limit=limit, offset=offset)


def _find_meeting(meeting_id: str, db: Session) -> Meeting:
    meeting = get_meeting(db, meeting_id)
    if meeting is None:
        raise HTTPException(404, "Meeting not found.")
    return meeting


@router.get("/{meeting_id}", response_model=MeetingRead)
def get_meeting_by_id(meeting_id: str, db: Session = Depends(get_db)) -> Meeting:
    return _find_meeting(meeting_id, db)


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
