from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.meeting import Meeting


def create_meeting(
    db: Session,
    *,
    filename: str,
    stored_path: str,
    meeting_id: str,
    content_type: str | None,
    file_size: int,
) -> Meeting:
    meeting = Meeting(
        id=meeting_id,
        filename=filename,
        stored_path=stored_path,
        content_type=content_type,
        file_size=file_size,
        status="uploaded",
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)
    return meeting


def get_meeting(db: Session, meeting_id: str) -> Meeting | None:
    return db.get(Meeting, meeting_id)


def list_meetings(db: Session, limit: int = 50, offset: int = 0) -> list[Meeting]:
    statement = select(Meeting).order_by(Meeting.created_at.desc()).offset(offset).limit(limit)
    return list(db.scalars(statement).all())
