import logging
import shutil
import subprocess
import tempfile
import wave
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import Settings

logger = logging.getLogger(__name__)


def resolve_ffmpeg(configured_path: str | None = None) -> str:
    """Locate the FFmpeg binary used to normalize audio/video inputs."""
    if configured_path:
        candidate = Path(configured_path)
        if candidate.is_file():
            return str(candidate)
        found = shutil.which(configured_path)
        if found:
            return found
        raise RuntimeError(f"Configured FFMPEG_PATH was not found: {configured_path}")

    found = shutil.which("ffmpeg")
    if not found:
        raise RuntimeError(
            "FFmpeg is not installed or not on PATH. Install FFmpeg or set FFMPEG_PATH in backend/.env."
        )
    return found


def extract_audio_with_ffmpeg(
    media_path: Path,
    output_dir: Path,
    *,
    ffmpeg_path: str | None = None,
) -> Path:
    """Extract a 16 kHz mono PCM WAV track from audio or video using FFmpeg."""
    ffmpeg = resolve_ffmpeg(ffmpeg_path)
    wav_path = output_dir / f"{media_path.stem}_16k.wav"
    command = [
        ffmpeg,
        "-nostdin",
        "-y",
        "-i",
        str(media_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        str(wav_path),
    ]
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0 or not wav_path.is_file() or wav_path.stat().st_size == 0:
        detail = (result.stderr or "").strip().splitlines()
        summary = detail[-1] if detail else "Unknown FFmpeg error."
        raise RuntimeError(f"FFmpeg audio extraction failed: {summary}")
    return wav_path


CHUNK_SECONDS = 30
SAMPLE_RATE = 16000


def _iter_pcm16_wav_chunks(wav_path: Path, chunk_seconds: int = CHUNK_SECONDS):
    """Yield (offset_seconds, float32_waveform) chunks and total duration without loading the whole file."""
    with wave.open(str(wav_path), "rb") as wav_file:
        channels = wav_file.getnchannels()
        sample_width = wav_file.getsampwidth()
        sample_rate = wav_file.getframerate()
        if channels != 1 or sample_width != 2 or sample_rate != SAMPLE_RATE:
            raise RuntimeError(
                f"Expected 16 kHz mono 16-bit PCM WAV from FFmpeg, got "
                f"rate={sample_rate}, channels={channels}, width={sample_width}."
            )
        total_frames = wav_file.getnframes()
        frames_per_chunk = sample_rate * chunk_seconds
        offset_frames = 0
        while offset_frames < total_frames:
            raw_frames = wav_file.readframes(frames_per_chunk)
            if not raw_frames:
                break
            chunk = np.frombuffer(raw_frames, dtype=np.int16).astype(np.float32) / 32768.0
            yield offset_frames / sample_rate, chunk
            offset_frames += len(chunk)


def _get_wav_duration(wav_path: Path) -> float | None:
    with wave.open(str(wav_path), "rb") as wav_file:
        sample_rate = wav_file.getframerate()
        if not sample_rate:
            return None
        return wav_file.getnframes() / sample_rate


@lru_cache(maxsize=2)
def _load_whisper_model(
    model_name: str,
    device: str,
    compute_type: str,
    cpu_threads: int,
):
    from faster_whisper import WhisperModel

    logger.info(
        "Loading faster-whisper model '%s' (device=%s, compute_type=%s, cpu_threads=%d)",
        model_name,
        device,
        compute_type,
        cpu_threads,
    )
    return WhisperModel(
        model_name,
        device=device,
        compute_type=compute_type,
        cpu_threads=max(1, cpu_threads),
        num_workers=1,
    )


def transcribe_audio_local(recording_path: Path, settings: Settings) -> dict[str, Any]:
    """Transcribe a local audio/video file using FFmpeg + chunked faster-whisper."""
    with tempfile.TemporaryDirectory(prefix="meetingiq_audio_") as temp_dir:
        wav_path = extract_audio_with_ffmpeg(
            recording_path,
            Path(temp_dir),
            ffmpeg_path=settings.ffmpeg_path,
        )
        duration = _get_wav_duration(wav_path)
        model = _load_whisper_model(
            settings.whisper_model,
            settings.whisper_device,
            settings.whisper_compute_type,
            settings.whisper_cpu_threads,
        )

        segments: list[dict[str, Any]] = []
        words: list[dict[str, Any]] = []
        text_parts: list[str] = []
        detected_language = settings.whisper_language or None
        chunk_seconds = max(10, settings.whisper_chunk_seconds)

        for offset_seconds, audio_chunk in _iter_pcm16_wav_chunks(
            wav_path,
            chunk_seconds=chunk_seconds,
        ):
            raw_segments, info = model.transcribe(
                audio_chunk,
                language=detected_language,
                beam_size=max(1, settings.whisper_beam_size),
                word_timestamps=True,
                vad_filter=settings.whisper_vad_filter,
            )
            if not detected_language:
                detected_language = getattr(info, "language", None) or None

            for segment in raw_segments:
                seg_text = (segment.text or "").strip()
                start = offset_seconds + float(segment.start)
                end = offset_seconds + float(segment.end)
                if seg_text and end > start:
                    segments.append({"start": round(start, 3), "end": round(end, 3), "text": seg_text})
                    text_parts.append(seg_text)
                for word in getattr(segment, "words", None) or []:
                    word_text = (word.word or "").strip()
                    w_start = offset_seconds + float(word.start)
                    w_end = offset_seconds + float(word.end)
                    if word_text and w_end > w_start:
                        words.append({"start": round(w_start, 3), "end": round(w_end, 3), "word": word_text})

        logger.info(
            "Local Whisper finished: language=%s, duration=%.1fs, segments=%d, words=%d",
            detected_language or "unknown",
            float(duration or 0.0),
            len(segments),
            len(words),
        )
        return {
            "text": " ".join(text_parts).strip(),
            "segments": segments,
            "words": words,
            "duration": duration,
        }


def _object_value(value: Any, key: str, default: Any = None) -> Any:
    if isinstance(value, dict):
        return value.get(key, default)
    return getattr(value, key, default)


def transcribe_audio_openai(recording_path: Path, settings: Settings) -> dict[str, Any]:
    """Transcribe a recording via the OpenAI Audio API."""
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured for OpenAI transcription.")

    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    with recording_path.open("rb") as recording:
        transcription = client.audio.transcriptions.create(
            model=settings.transcription_model,
            file=recording,
            response_format="verbose_json",
            timestamp_granularities=["word", "segment"],
        )

    transcript_text = str(_object_value(transcription, "text", "") or "").strip()
    raw_segments = _object_value(transcription, "segments", []) or []
    raw_words = _object_value(transcription, "words", []) or []

    segments = [
        {
            "start": float(_object_value(segment, "start", 0.0)),
            "end": float(_object_value(segment, "end", 0.0)),
            "text": str(_object_value(segment, "text", "")).strip(),
        }
        for segment in raw_segments
        if float(_object_value(segment, "end", 0.0)) > float(_object_value(segment, "start", 0.0))
        and str(_object_value(segment, "text", "")).strip()
    ]
    words = [
        {
            "start": float(_object_value(word, "start", 0.0)),
            "end": float(_object_value(word, "end", 0.0)),
            "word": str(_object_value(word, "word", "")),
        }
        for word in raw_words
    ]
    return {
        "text": transcript_text,
        "segments": segments,
        "words": words,
        "duration": None,
    }


def transcribe_recording(recording_path: Path, settings: Settings) -> dict[str, Any]:
    """Dispatch transcription to the configured provider."""
    provider = settings.transcription_provider
    if provider == "faster-whisper":
        return transcribe_audio_local(recording_path, settings)
    if provider == "openai":
        return transcribe_audio_openai(recording_path, settings)
    raise RuntimeError(f"Unsupported TRANSCRIPTION_PROVIDER: {provider}")
