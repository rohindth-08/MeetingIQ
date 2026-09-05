"""
Diagnostic script: isolate Whisper transcription WITHOUT Streamlit or Pyannote.

Tests ONLY the first 30 seconds of the processed WAV.
"""
import sys
import os
import wave
import numpy as np

# ── 1. System info ────────────────────────────────────────────────────────────
print("=" * 60)
print("SYSTEM DIAGNOSTICS")
print("=" * 60)

try:
    import psutil
    ram = psutil.virtual_memory()
    print(f"Total RAM   : {ram.total / 1e9:.2f} GB")
    print(f"Available   : {ram.available / 1e9:.2f} GB")
    print(f"Used        : {ram.used / 1e9:.2f} GB ({ram.percent}%)")
except ImportError:
    print("psutil not installed — skipping RAM info")

# ── 2. Locate the processed WAV ───────────────────────────────────────────────
processed_dir = os.path.join(os.path.dirname(__file__), "data", "processed")
wav_files = [os.path.join(processed_dir, f) for f in os.listdir(processed_dir) if f.endswith(".wav")] if os.path.isdir(processed_dir) else []
WAV_PATH = wav_files[0] if wav_files else os.path.join(processed_dir, "mock_meeting_16k_mono.wav")

print()
print("=" * 60)
print("WAV FILE DIAGNOSTICS")
print("=" * 60)
print(f"Path        : {WAV_PATH}")
print(f"Exists      : {os.path.exists(WAV_PATH)}")
if os.path.exists(WAV_PATH):
    print(f"Size        : {os.path.getsize(WAV_PATH) / 1e6:.1f} MB")

# ── 3. Inspect WAV metadata ───────────────────────────────────────────────────
with wave.open(WAV_PATH, "rb") as wf:
    n_channels   = wf.getnchannels()
    sample_rate  = wf.getframerate()
    sample_width = wf.getsampwidth()
    n_frames     = wf.getnframes()
    duration_sec = n_frames / sample_rate

    print(f"Channels    : {n_channels}")
    print(f"Sample rate : {sample_rate} Hz")
    print(f"Sample width: {sample_width} bytes")
    print(f"Frames      : {n_frames}")
    print(f"Duration    : {duration_sec:.1f} s  ({duration_sec/60:.1f} min)")

# ── 4. Load only the first 30 seconds as float32 ─────────────────────────────
CHUNK_SECONDS = 30
SAMPLE_RATE   = 16_000
chunk_samples = CHUNK_SECONDS * SAMPLE_RATE

print()
print("=" * 60)
print(f"LOADING FIRST {CHUNK_SECONDS}s AS NUMPY ARRAY")
print("=" * 60)

with wave.open(WAV_PATH, "rb") as wf:
    raw_bytes = wf.readframes(chunk_samples)

chunk_audio = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0

print(f"Shape       : {chunk_audio.shape}")
print(f"Dtype       : {chunk_audio.dtype}")
print(f"Min / Max   : {chunk_audio.min():.4f} / {chunk_audio.max():.4f}")
print(f"Array bytes : {chunk_audio.nbytes / 1e6:.2f} MB")

# ── 5. Load Whisper model ─────────────────────────────────────────────────────
print()
print("=" * 60)
print("LOADING WHISPER MODEL: base")
print("=" * 60)

import whisper
model = whisper.load_model("base")
print("Model loaded OK.")

# ── 6. Transcribe first 30 seconds ───────────────────────────────────────────
print()
print("=" * 60)
print(f"TRANSCRIBING FIRST {CHUNK_SECONDS} SECONDS (fp16=False)")
print("=" * 60)

result = model.transcribe(chunk_audio, fp16=False, language=None)

print()
print(f"Detected language : {result.get('language', 'unknown')}")
print(f"Number of segments: {len(result['segments'])}")
print()
print("SEGMENTS:")
for seg in result["segments"]:
    print(f"  [{seg['start']:.2f} -> {seg['end']:.2f}]  {seg['text'].strip()}")

print()
print("=" * 60)
print("DIAGNOSTIC COMPLETE — all steps passed.")
print("=" * 60)
