from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint_returns_ok() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "meetingiq-api"}


from io import BytesIO

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app


def test_meeting_upload_is_persisted_when_queue_is_unavailable(tmp_path, monkeypatch):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=test_engine, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    def unavailable_queue():
        raise ConnectionError("Redis is unavailable")

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr("app.api.v1.meetings.get_queue", unavailable_queue)
    monkeypatch.setattr(
        "app.api.v1.meetings.get_settings",
        lambda: type(
            "TestSettings",
            (),
            {"upload_dir": tmp_path, "max_upload_bytes": 1024},
        )(),
    )

    try:
        with TestClient(app) as test_client:
            response = test_client.post(
                "/api/v1/meetings/upload",
                files={"file": ("planning.wav", BytesIO(b"fake audio bytes"), "audio/wav")},
            )

        assert response.status_code == 201
        meeting = response.json()
        assert meeting["filename"] == "planning.wav"
        assert meeting["status"] == "uploaded"
        assert "Queue unavailable" in meeting["error_message"]
        assert (tmp_path / f'{meeting["id"]}.wav').exists()

        with TestClient(app) as test_client:
            listed = test_client.get("/api/v1/meetings")
        assert listed.status_code == 200
        assert any(item["id"] == meeting["id"] for item in listed.json())
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()
