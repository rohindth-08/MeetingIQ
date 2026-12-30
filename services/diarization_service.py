import logging
import os
import wave
from pathlib import Path

import numpy as np
import torch
from dotenv import load_dotenv
from pyannote.audio import Pipeline

load_dotenv()
logger = logging.getLogger(__name__)


class DiarizationService:
    def __init__(self, enable_pyannote: bool = False):
        self.pipeline = None
        self.enable_pyannote = enable_pyannote
        self.hf_token = os.getenv("HUGGINGFACE_TOKEN")

    def load_pipeline(self):
        if self.pipeline is None:
            if not self.hf_token:
                raise ValueError(
                    "HUGGINGFACE_TOKEN is not set. Configure it to enable Pyannote diarization."
                )
            logger.info("Loading Pyannote speaker diarization pipeline")
            self.pipeline = Pipeline.from_pretrained(
                "pyannote/speaker-diarization-3.1", token=self.hf_token
            )
            if torch.cuda.is_available():
                self.pipeline.to(torch.device("cuda"))

    def _read_wav_as_tensor(self, audio_file_path: Path):
        with wave.open(str(audio_file_path), "rb") as wf:
            sample_rate = wf.getframerate()
            n_channels = wf.getnchannels()
            sample_width = wf.getsampwidth()
            raw_bytes = wf.readframes(wf.getnframes())

        if sample_width != 2:
            raise ValueError("Diarization expects 16-bit PCM WAV audio.")
        audio_np = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        if n_channels > 1:
            audio_np = audio_np.reshape(-1, n_channels).T
        else:
            audio_np = audio_np.reshape(1, -1)
        return torch.from_numpy(audio_np), sample_rate

    def diarize(self, audio_file_path: Path, enable_pyannote: bool = None) -> list:
        """Return real speaker turns; an empty list means diarization is unavailable."""
        use_pyannote = self.enable_pyannote if enable_pyannote is None else enable_pyannote
        if not use_pyannote:
            logger.info("Speaker diarization disabled; speaker labels will be Unknown.")
            return []

        try:
            self.load_pipeline()
            waveform, sample_rate = self._read_wav_as_tensor(audio_file_path)
            diarization = self.pipeline({"waveform": waveform, "sample_rate": sample_rate})
            annotation = getattr(diarization, "speaker_diarization", diarization)
            return [
                {"start": float(turn.start), "end": float(turn.end), "speaker": str(speaker)}
                for turn, _, speaker in annotation.itertracks(yield_label=True)
                if turn.end > turn.start
            ]
        except Exception:
            logger.exception("Pyannote diarization failed; returning unknown speaker labels.")
            return []
