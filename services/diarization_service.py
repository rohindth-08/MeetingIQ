import os
import wave
import numpy as np
from pathlib import Path
import torch
from pyannote.audio import Pipeline
from dotenv import load_dotenv

load_dotenv()

class DiarizationService:
    def __init__(self, enable_pyannote: bool = False):
        self.pipeline = None
        self.enable_pyannote = enable_pyannote
        self.hf_token = os.getenv("HUGGINGFACE_TOKEN")

    def load_pipeline(self):
        if self.pipeline is None:
            if not self.hf_token:
                raise ValueError("HUGGINGFACE_TOKEN is not set in .env. Required for Pyannote Diarization.")
                
            print("Loading Pyannote Diarization pipeline...")
            self.pipeline = Pipeline.from_pretrained(
                "pyannote/speaker-diarization-3.1",
                token=self.hf_token
            )
            if torch.cuda.is_available():
                self.pipeline.to(torch.device("cuda"))

    def _read_wav_as_tensor(self, audio_file_path: Path):
        with wave.open(str(audio_file_path), "rb") as wf:
            sample_rate = wf.getframerate()
            n_channels = wf.getnchannels()
            n_frames = wf.getnframes()
            raw_bytes = wf.readframes(n_frames)
            
        audio_np = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        if n_channels > 1:
            audio_np = audio_np.reshape(-1, n_channels).T
        else:
            audio_np = audio_np.reshape(1, -1)
            
        waveform = torch.from_numpy(audio_np)
        return waveform, sample_rate

    def _fast_diarize(self, audio_file_path: Path) -> list:
        """
        Instant sub-second fallback diarization when Pyannote is disabled or fast mode is requested.
        Reads total audio duration and returns a default speaker coverage segment.
        """
        try:
            with wave.open(str(audio_file_path), "rb") as wf:
                sample_rate = wf.getframerate()
                n_frames = wf.getnframes()
                duration = n_frames / float(sample_rate) if sample_rate else 0.0
        except Exception:
            duration = 3600.0

        return [{"start": 0.0, "end": max(duration, 1.0), "speaker": "SPEAKER_00"}]

    def diarize(self, audio_file_path: Path, enable_pyannote: bool = None) -> list:
        """
        Performs speaker diarization on the audio file.
        Returns a list of dictionaries with 'start', 'end', and 'speaker'.
        """
        use_pyannote = self.enable_pyannote if enable_pyannote is None else enable_pyannote

        if not use_pyannote:
            print(f"[Diarization] Fast mode active: Bypassing heavy Pyannote pipeline for {audio_file_path}")
            return self._fast_diarize(audio_file_path)

        try:
            self.load_pipeline()
            print(f"[Diarization] Running Pyannote pipeline on {audio_file_path}...")
            
            waveform, sample_rate = self._read_wav_as_tensor(audio_file_path)
            diarization = self.pipeline({"waveform": waveform, "sample_rate": sample_rate})
            annotation = getattr(diarization, "speaker_diarization", diarization)
            
            segments = []
            for turn, _, speaker in annotation.itertracks(yield_label=True):
                segments.append({
                    "start": turn.start,
                    "end": turn.end,
                    "speaker": speaker
                })
                
            return segments
        except Exception as e:
            print(f"[Diarization] Pyannote failed ({e}). Falling back to fast diarization.")
            return self._fast_diarize(audio_file_path)

