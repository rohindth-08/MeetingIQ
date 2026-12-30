import logging

from sqlalchemy import update

from app.db.session import SessionLocal
from app.models.meeting import Meeting

logger = logging.getLogger(__name__)


def process_meeting(meeting_id: str) -> None:
    """
    Worker entry point.

    The AI pipeline adapter is intentionally not invoked until the legacy
    Whisper/Pyannote services are packaged for the backend worker. This task
    records an explicit failure rather than pretending an upload was analyzed.
    """
    with SessionLocal() as db:
        meeting = db.get(Meeting, meeting_id)
        if meeting is None:
            logger.error("Meeting %s does not exist", meeting_id)
            return
        meeting.status = "failed"
        meeting.error_message = (
            "AI processing adapter is not configured yet. The upload is saved; "
            "connect the Whisper/Pyannote pipeline to enable analysis."
        )
        db.commit()
