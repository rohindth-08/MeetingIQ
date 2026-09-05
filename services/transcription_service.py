import os
import wave
import numpy as np
import whisper
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Model size is configurable via environment variable
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "tiny")
SAMPLE_RATE = 16_000  # AudioProcessor always outputs 16 kHz mono WAV


class TranscriptionService:
    def __init__(self, model_size: str = None, language: str = "en", fast_mode: bool = True):
        self.model_size = model_size or WHISPER_MODEL
        self.language = language
        self.fast_mode = fast_mode
        self.model = None

    def load_model(self):
        if self.model is None:
            print(f"[Whisper] Loading model: {self.model_size}")
            self.model = whisper.load_model(self.model_size)

    def _read_wav_as_float32(self, audio_path: Path) -> np.ndarray:
        """
        Read a 16-bit PCM 16 kHz mono WAV into a float32 numpy array
        without invoking ffmpeg. This bypasses Whisper's internal
        subprocess call to ffmpeg which fails when ffmpeg is not in PATH.
        """
        with wave.open(str(audio_path), "rb") as wf:
            assert wf.getframerate() == SAMPLE_RATE, (
                f"Expected 16000 Hz WAV, got {wf.getframerate()} Hz. "
                "Run AudioProcessor first."
            )
            assert wf.getnchannels() == 1, (
                "Expected mono audio. Run AudioProcessor first."
            )
            n_frames = wf.getnframes()
            raw_bytes = wf.readframes(n_frames)

        # Convert 16-bit PCM → float32 in [-1.0, 1.0]
        audio = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        return audio

    def transcribe(
        self,
        audio_file_path: Path,
        progress_callback=None,
        language: str = None,
        fast_mode: bool = None
    ) -> list:
        """
        Transcribe a processed 16 kHz mono WAV file using optimized Whisper inference.

        Args:
            audio_file_path:    Path to the 16 kHz mono WAV produced by AudioProcessor.
            progress_callback:  Optional callable(chunk_index, total_chunks) for UI updates.
            language:           Language code (e.g., "en"). Pass None for auto-detection.
            fast_mode:          If True, uses greedy decoding (beam_size=1) for maximum speed.

        Returns:
            List of dicts: [{"start": float, "end": float, "text": str}, ...]
            Timestamps are absolute (relative to the full meeting start).
        """
        self.load_model()
        use_language = self.language if language is None else language
        use_fast = self.fast_mode if fast_mode is None else fast_mode

        print(f"[Whisper] Loading audio: {audio_file_path}")
        full_audio = self._read_wav_as_float32(audio_file_path)
        total_samples = len(full_audio)
        total_seconds = total_samples / SAMPLE_RATE

        # For recordings under 5 minutes, single-pass transcription is significantly faster
        if total_seconds <= 300:
            chunk_seconds = total_seconds + 1.0
        else:
            chunk_seconds = 180.0  # 3-minute chunks reduce Python iteration overhead

        chunk_samples = int(chunk_seconds * SAMPLE_RATE)
        total_chunks = max(1, int(np.ceil(total_samples / chunk_samples)))

        print(f"[Whisper] Duration: {total_seconds:.1f}s -> {total_chunks} chunk(s) (fast_mode={use_fast}, language={use_language})")

        # Whisper decoding parameters for high performance
        transcribe_kwargs = {
            "fp16": False,
            "language": use_language,
        }
        if use_fast:
            transcribe_kwargs.update({
                "beam_size": 1,
                "best_of": 1,
                "temperature": 0.0,
                "condition_on_previous_text": False,
            })

        all_segments = []

        for chunk_idx in range(total_chunks):
            chunk_start_sample = chunk_idx * chunk_samples
            chunk_end_sample = min(chunk_start_sample + chunk_samples, total_samples)
            chunk_start_sec = chunk_start_sample / SAMPLE_RATE

            chunk_audio = full_audio[chunk_start_sample:chunk_end_sample].copy()

            if progress_callback:
                progress_callback(chunk_idx + 1, total_chunks)

            result = self.model.transcribe(chunk_audio, **transcribe_kwargs)

            for seg in result.get("segments", []):
                all_segments.append({
                    "start": round(seg["start"] + chunk_start_sec, 3),
                    "end":   round(seg["end"]   + chunk_start_sec, 3),
                    "text":  seg["text"].strip(),
                })

            del chunk_audio

        del full_audio

        print(f"[Whisper] Done — {len(all_segments)} segments transcribed.")
        return all_segments

