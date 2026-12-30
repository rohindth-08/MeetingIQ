import json
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.meeting import Meeting
from app.models.transcript_chunk import TranscriptChunk
from app.services import analysis as analysis_service
from app.services import rag as rag_service
from app.services import transcription as transcription_service


def test_resolve_ffmpeg_finds_missing_configured_path():
    with pytest.raises(RuntimeError, match="FFMPEG_PATH"):
        transcription_service.resolve_ffmpeg("C:/does/not/exist/ffmpeg.exe")


def test_transcribe_recording_dispatches_to_local_whisper(tmp_path, monkeypatch):
    fake_recording = tmp_path / "sample.mp4"
    fake_recording.write_bytes(b"mp4")
    called = {}

    def fake_local(path, settings):
        called["path"] = path
        called["provider"] = settings.transcription_provider
        return {"text": "Hello team.", "segments": [], "words": [], "duration": 2.0}

    monkeypatch.setattr(transcription_service, "transcribe_audio_local", fake_local)
    settings = Settings(transcription_provider="faster-whisper")
    result = transcription_service.transcribe_recording(fake_recording, settings)

    assert result["text"] == "Hello team."
    assert called == {"path": fake_recording, "provider": "faster-whisper"}


def test_analyze_transcript_gemini_requires_api_key():
    settings = Settings(analysis_provider="gemini", gemini_api_key=None)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        analysis_service.analyze_transcript(
            [{"start": 0.0, "end": 1.0, "speaker": "Unknown", "text": "Hello"}],
            settings,
        )


def test_analyze_transcript_gemini_validates_structured_json(monkeypatch):
    payload = {
        "summary": "Discussed launch milestones.",
        "key_notes": [{"topic": "Launch", "point": "Beta next week", "timestamp": "00:05", "speaker": "Unknown"}],
        "decisions": [{"decision": "Ship beta Friday", "speaker": "Unknown", "timestamp": "00:10", "evidence": "Agreed"}],
        "action_items": [{"task": "Update docs", "owner": "Unassigned", "deadline": None, "timestamp": "00:15", "priority": "high"}],
        "open_questions": [{"question": "Need QA signoff?", "timestamp": "00:20", "speaker": "Unknown"}],
    }

    class FakeInteractions:
        def create(self, **kwargs):
            assert kwargs["model"] == "gemini-helium"
            assert kwargs["response_format"]["mime_type"] == "application/json"
            return SimpleNamespace(output_text=json.dumps(payload))

    class FakeGenAIModule:
        class Client:
            def __init__(self, api_key):
                assert api_key == "test-key"
                self.interactions = FakeInteractions()

    import sys

    fake_google = SimpleNamespace(genai=FakeGenAIModule)
    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.genai", FakeGenAIModule)

    settings = Settings(analysis_provider="gemini", gemini_api_key="test-key")
    result = analysis_service.analyze_transcript(
        [{"start": 0.0, "end": 5.0, "speaker": "Unknown", "text": "Let's ship beta Friday."}],
        settings,
    )

    assert result["summary"] == "Discussed launch milestones."
    assert result["decisions"][0]["decision"] == "Ship beta Friday"
    assert result["action_items"][0]["owner"] == "Unassigned"


def test_rag_retrieve_skips_mismatched_embedding_dimensions(monkeypatch):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=test_engine, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    try:
        with testing_session() as db:
            meeting = Meeting(
                id="m-1",
                filename="demo.mp4",
                stored_path="demo.mp4",
                file_size=123,
                status="completed",
            )
            db.add(meeting)
            db.add(
                TranscriptChunk(
                    meeting_id="m-1",
                    chunk_index=0,
                    start_seconds=0.0,
                    end_seconds=5.0,
                    speaker="Unknown",
                    content="Old 2D embedding chunk",
                    embedding=[1.0, 0.0],
                )
            )
            db.add(
                TranscriptChunk(
                    meeting_id="m-1",
                    chunk_index=1,
                    start_seconds=5.0,
                    end_seconds=10.0,
                    speaker="Unknown",
                    content="Matching 3D embedding chunk",
                    embedding=[1.0, 0.0, 0.0],
                )
            )
            db.commit()

            monkeypatch.setattr(rag_service, "_embed", lambda texts, is_query=False: [[1.0, 0.0, 0.0]])
            results = rag_service.retrieve(db, "test question", limit=5)

            assert len(results) == 1
            assert results[0][0].content == "Matching 3D embedding chunk"
            assert results[0][2] == pytest.approx(1.0)
    finally:
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


def test_meeting_upload_uses_direct_fallback_in_development(tmp_path, monkeypatch):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=test_engine, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)
    processed_ids = []

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    def unavailable_queue():
        raise ConnectionError("Redis is unavailable")

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr("app.api.v1.meetings.get_queue", unavailable_queue)
    monkeypatch.setattr("app.api.v1.meetings.process_meeting", lambda mid: processed_ids.append(mid))
    monkeypatch.setattr(
        "app.api.v1.meetings.get_settings",
        lambda: Settings(
            environment="development",
            direct_processing_fallback=True,
            upload_dir=tmp_path,
            max_upload_bytes=1024,
        ),
    )

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/meetings/upload",
                files={"file": ("demo.wav", BytesIO(b"fake audio bytes"), "audio/wav")},
            )
            assert response.status_code == 201
            meeting = response.json()
            assert meeting["status"] == "queued"
            assert meeting["error_message"] is None
            assert processed_ids == [meeting["id"]]
            assert (tmp_path / f'{meeting["id"]}.wav').exists()
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()
