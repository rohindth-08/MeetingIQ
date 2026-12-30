import logging

from app.db.session import SessionLocal
from app.models.meeting import Meeting

logger = logging.getLogger(__name__)


def process_meeting(meeting_id: str) -> None:
    """
    RQ worker entry point.

    This records a truthful terminal state until the existing Whisper/Pyannote
    pipeline is packaged behind the backend's AI adapter. It deliberately
    never marks an uploaded file as analyzed without running that pipeline.
    """
    with SessionLocal() as db:
        meeting = db.get(Meeting, meeting_id)
        if meeting is None:
            logger.error("Meeting %s does not exist", meeting_id)
            return

        meeting.status = "failed"
        meeting.error_message = (
            "AI pipeline adapter is not connected yet. The recording is stored "
            "and queued infrastructure is available, but transcription and "
            "analysis have not run."
        )
        db.commit()
        logger.warning("Meeting %s awaits AI pipeline adapter", meeting_id)
