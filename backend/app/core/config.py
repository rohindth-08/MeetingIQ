from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "MeetingIQ API"
    api_v1_prefix: str = "/api/v1"
    environment: str = "development"
    cors_origins: list[str] = ["http://localhost:3000"]
    database_url: str = "sqlite:///./meetingiq.db"
    redis_url: str = "redis://localhost:6379/0"
    upload_dir: Path = Path("data/uploads")
    max_upload_bytes: int = 5 * 1024 * 1024 * 1024  # 5 GiB (5,368,709,120 bytes)
    job_timeout_seconds: int = 1800
    direct_processing_fallback: bool = True

    # Provider selection
    transcription_provider: Literal["faster-whisper", "openai"] = "faster-whisper"
    analysis_provider: Literal["gemini", "openai"] = "gemini"
    embedding_provider: Literal["gemini", "openai"] = "gemini"

    # Local Whisper (faster-whisper + FFmpeg)
    whisper_model: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_language: str | None = None
    whisper_cpu_threads: int = 1
    whisper_beam_size: int = 1
    whisper_chunk_seconds: int = 30
    whisper_vad_filter: bool = False
    ffmpeg_path: str | None = None

    # Gemini API
    gemini_api_key: str | None = None
    gemini_analysis_model: str = "gemini-helium"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_embedding_dimensions: int = 768

    # Optional OpenAI API (legacy/fallback provider)
    openai_api_key: str | None = None
    transcription_model: str = "whisper-1"
    analysis_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"

    # Optional Pyannote speaker diarization
    huggingface_token: str | None = None

    # Retrieval tuning
    rag_min_score: float = 0.18

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
