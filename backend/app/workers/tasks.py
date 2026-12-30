import logging
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.meeting import Meeting
from app.services.analysis import analyze_transcript
from app.services.diarization import (
    diarize_audio,
    merge_segments_with_speakers,
    merge_words_with_speakers,
)
from app.services.rag import index_meeting
from app.services.transcription import transcribe_recording

logger = logging.getLogger(__name__)


def _align_transcript(
    *,
    transcript_text: str,
    segments: list[dict[str, Any]],
    words: list[dict[str, Any]],
    turns: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if words and turns:
        return merge_words_with_speakers(words, turns)
    if segments:
        return merge_segments_with_speakers(segments, turns)
    return [{
        "start": 0.0,
        "end": 0.0,
        "speaker": "Unknown",
        "text": transcript_text,
    }]


def process_meeting(meeting_id: str) -> None:
    """Transcribe, optionally diarize, analyze and index a recording."""
    settings = get_settings()
    with SessionLocal() as db:
        meeting = db.get(Meeting, meeting_id)
        if meeting is None:
            logger.error("Meeting %s does not exist", meeting_id)
            return

        meeting.status = "processing"
        meeting.diarization_status = "pending"
        meeting.error_message = None
        db.commit()

        try:
            recording_path = Path(meeting.stored_path)
            if not recording_path.is_file():
                raise FileNotFoundError("Stored recording is missing.")

            transcription = transcribe_recording(recording_path, settings)
            transcript_text = str(transcription.get("text") or "").strip()
            segments = list(transcription.get("segments") or [])
            words = list(transcription.get("words") or [])
            duration = transcription.get("duration")

            if not transcript_text:
                meeting.status = "failed"
                meeting.error_message = "The transcription provider returned an empty transcript."
                db.commit()
                return

            turns: list[dict[str, Any]] = []
            if settings.huggingface_token:
                try:
                    turns = diarize_audio(recording_path, settings.huggingface_token)
                    meeting.diarization_status = "completed" if turns else "no_speakers"
                except ImportError:
                    logger.warning(
                        "Pyannote diarization requested for %s, but pyannote.audio is not installed.",
                        meeting_id,
                    )
                    meeting.diarization_status = "not_installed"
                except Exception:
                    logger.exception("Pyannote diarization failed for meeting %s", meeting_id)
                    meeting.diarization_status = "failed"
            else:
                meeting.diarization_status = "not_configured"

            aligned_segments = _align_transcript(
                transcript_text=transcript_text,
                segments=segments,
                words=words,
                turns=turns,
            )

            meeting.transcript_json = aligned_segments
            meeting.duration_seconds = duration or max(
                (segment["end"] for segment in aligned_segments), default=None
            )
            db.commit()

            analysis = analyze_transcript(aligned_segments, settings)
            meeting.analysis_json = analysis
            meeting.status = "completed"
            meeting.error_message = None
            db.commit()

            try:
                count = index_meeting(db, meeting_id, aligned_segments)
                logger.info("Indexed %s transcript chunks for meeting %s", count, meeting_id)
            except Exception:
                logger.exception("Transcript indexing failed for meeting %s", meeting_id)
        except MemoryError:
            logger.exception("Out of memory while processing meeting %s", meeting_id)
            meeting.status = "failed"
            meeting.error_message = (
                "Insufficient memory to run local transcription. Close memory-heavy apps "
                "or switch WHISPER_MODEL to a smaller model (for example 'tiny')."
            )
            db.commit()
        except RuntimeError as exc:
            logger.error("Meeting processing configuration/runtime error for %s: %s", meeting_id, exc)
            meeting.status = "failed"
            meeting.error_message = str(exc)
            db.commit()
        except Exception:
            logger.exception("Meeting processing failed for %s", meeting_id)
            meeting.status = "failed"
            meeting.error_message = "AI processing failed. Check worker logs and provider configuration."
            db.commit()
