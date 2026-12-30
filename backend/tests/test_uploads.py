from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.meeting import Meeting

FIVE_GIB = 5 * 1024 * 1024 * 1024  # 5,368,709,120 bytes


def _make_client_env(tmp_path: Path, monkeypatch, *, max_upload_bytes: int):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=test_engine, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    def unavailable_queue():
        raise ConnectionError("Redis unavailable")

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr("app.api.v1.meetings.get_queue", unavailable_queue)
    monkeypatch.setattr(
        "app.api.v1.meetings.get_settings",
        lambda: Settings(
            environment="production",
            direct_processing_fallback=False,
            upload_dir=tmp_path,
            max_upload_bytes=max_upload_bytes,
        ),
    )
    return test_engine, testing_session


def test_default_max_upload_bytes_is_5_gib():
    assert Settings().max_upload_bytes == FIVE_GIB


def test_meeting_file_size_column_supports_large_bigint():
    col_type = Meeting.__table__.columns["file_size"].type
    assert isinstance(col_type, BigInteger)


def test_small_valid_upload_persists_without_part_files(tmp_path, monkeypatch):
    engine, _ = _make_client_env(tmp_path, monkeypatch, max_upload_bytes=1024 * 1024)
    payload = b"small wav bytes" * 10
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/meetings/upload",
                files={"file": ("small.wav", BytesIO(payload), "audio/wav")},
            )
            assert response.status_code == 201
            data = response.json()
            assert data["filename"] == "small.wav"
            assert data["file_size"] == len(payload)
            assert data["has_transcript"] is False
            assert data["has_analysis"] is False
            saved = tmp_path / f'{data["id"]}.wav'
            assert saved.read_bytes() == payload
            assert list(tmp_path.glob("*.part")) == []
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_unsupported_format_returns_415_and_writes_nothing(tmp_path, monkeypatch):
    engine, _ = _make_client_env(tmp_path, monkeypatch, max_upload_bytes=1024 * 1024)
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/meetings/upload",
                files={"file": ("notes.txt", BytesIO(b"not audio"), "text/plain")},
            )
            assert response.status_code == 415
            assert list(tmp_path.iterdir()) == []
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_empty_upload_returns_400_and_cleans_up(tmp_path, monkeypatch):
    engine, _ = _make_client_env(tmp_path, monkeypatch, max_upload_bytes=1024 * 1024)
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/meetings/upload",
                files={"file": ("empty.mp3", BytesIO(b""), "audio/mpeg")},
            )
            assert response.status_code == 400
            assert list(tmp_path.iterdir()) == []
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_exact_boundary_size_upload_succeeds(tmp_path, monkeypatch):
    limit = 64 * 1024  # 64 KiB exact boundary
    engine, _ = _make_client_env(tmp_path, monkeypatch, max_upload_bytes=limit)
    payload = b"A" * limit
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/meetings/upload",
                files={"file": ("boundary.mp4", BytesIO(payload), "video/mp4")},
            )
            assert response.status_code == 201
            data = response.json()
            assert data["file_size"] == limit
            assert (tmp_path / f'{data["id"]}.mp4').stat().st_size == limit
            assert list(tmp_path.glob("*.part")) == []
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_oversized_upload_returns_413_and_cleans_up(tmp_path, monkeypatch):
    limit = 64 * 1024
    engine, testing_session = _make_client_env(tmp_path, monkeypatch, max_upload_bytes=limit)
    payload = b"B" * (limit + 1)
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/meetings/upload",
                files={"file": ("toolarge.mp4", BytesIO(payload), "video/mp4")},
            )
            assert response.status_code == 413
            assert list(tmp_path.iterdir()) == []
            with testing_session() as db:
                assert db.query(Meeting).count() == 0
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_oversized_content_length_preflight_returns_413_immediately(tmp_path, monkeypatch):
    engine, _ = _make_client_env(tmp_path, monkeypatch, max_upload_bytes=FIVE_GIB)
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/meetings/upload",
                headers={
                    "Content-Type": "multipart/form-data; boundary=testboundary",
                    "Content-Length": str(FIVE_GIB + 10 * 1024 * 1024),
                },
                content=b"",
            )
            assert response.status_code == 413
            assert "5 GB" in response.json()["detail"]
            assert list(tmp_path.iterdir()) == []
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_large_streamed_upload_5mb_succeeds_without_temp_artifacts(tmp_path, monkeypatch):
    size = 5 * 1024 * 1024
    engine, _ = _make_client_env(tmp_path, monkeypatch, max_upload_bytes=FIVE_GIB)
    payload = b"01234567" * (size // 8)
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/meetings/upload",
                files={"file": ("five_mb.m4a", BytesIO(payload), "audio/mp4")},
            )
            assert response.status_code == 201
            data = response.json()
            assert data["file_size"] == size
            saved = tmp_path / f'{data["id"]}.m4a'
            assert saved.stat().st_size == size
            assert list(tmp_path.glob("*.part")) == []
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_partial_truncated_multipart_upload_cleans_up_part_file(tmp_path, monkeypatch):
    engine, testing_session = _make_client_env(tmp_path, monkeypatch, max_upload_bytes=1024 * 1024)
    boundary = "truncboundary"
    truncated_body = (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="file"; filename="partial.wav"\r\n'
        "Content-Type: audio/wav\r\n\r\n"
        + ("X" * 4096)
    ).encode("utf-8")
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/meetings/upload",
                headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
                content=truncated_body,
            )
            assert response.status_code == 400
            assert list(tmp_path.iterdir()) == []
            with testing_session() as db:
                assert db.query(Meeting).count() == 0
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_upload_rejects_missing_file_field(tmp_path, monkeypatch):
    engine, _ = _make_client_env(tmp_path, monkeypatch, max_upload_bytes=1024 * 1024)
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/meetings/upload",
                data={"note": "no file attached"},
            )
            assert response.status_code == 400
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_retry_meeting_reschedules_failed_upload_and_rejects_active(tmp_path, monkeypatch):
    engine, testing_session = _make_client_env(tmp_path, monkeypatch, max_upload_bytes=1024 * 1024)
    scheduled = []
    monkeypatch.setattr("app.api.v1.meetings.process_meeting", lambda mid: scheduled.append(mid))
    monkeypatch.setattr(
        "app.api.v1.meetings.get_settings",
        lambda: Settings(
            environment="development",
            direct_processing_fallback=True,
            upload_dir=tmp_path,
            max_upload_bytes=1024 * 1024,
        ),
    )

    recording = tmp_path / "m-failed.wav"
    recording.write_bytes(b"audio")
    try:
        with testing_session() as db:
            db.add(
                Meeting(
                    id="m-failed",
                    filename="failed.wav",
                    stored_path=str(recording),
                    file_size=5,
                    status="failed",
                    error_message="Previous error",
                )
            )
            db.add(
                Meeting(
                    id="m-active",
                    filename="active.wav",
                    stored_path=str(recording),
                    file_size=5,
                    status="processing",
                )
            )
            db.commit()

        with TestClient(app) as client:
            retry_resp = client.post("/api/v1/meetings/m-failed/retry")
            assert retry_resp.status_code == 200
            assert retry_resp.json()["status"] == "queued"
            assert retry_resp.json()["error_message"] is None
            assert scheduled == ["m-failed"]

            active_resp = client.post("/api/v1/meetings/m-active/retry")
            assert active_resp.status_code == 409
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.mark.parametrize("ext", [".wav", ".mp3", ".m4a", ".mp4", ".mpeg", ".mpga", ".webm", ".ogg"])
def test_all_supported_extensions_accepted(tmp_path, monkeypatch, ext):
    engine, _ = _make_client_env(tmp_path, monkeypatch, max_upload_bytes=1024)
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/meetings/upload",
                files={"file": (f"clip{ext}", BytesIO(b"abc"), "application/octet-stream")},
            )
            assert response.status_code == 201
            assert response.json()["file_size"] == 3
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
