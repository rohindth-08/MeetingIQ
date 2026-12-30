from functools import lru_cache
from pathlib import Path
from typing import Any


@lru_cache(maxsize=1)
def _load_pipeline(token: str):
    from pyannote.audio import Pipeline

    pipeline = Pipeline.from_pretrained(
        "pyannote/speaker-diarization-3.1",
        token=token,
    )
    if pipeline is None:
        raise RuntimeError("Could not load the Pyannote speaker diarization pipeline.")
    return pipeline


def diarize_audio(audio_path: Path, token: str) -> list[dict[str, Any]]:
    """Return real speaker turns from Pyannote; never synthesize speaker labels."""
    if not token:
        raise ValueError("HUGGINGFACE_TOKEN is not configured.")
    pipeline = _load_pipeline(token)
    diarization = pipeline(str(audio_path))
    annotation = getattr(diarization, "speaker_diarization", diarization)
    return [
        {"start": float(turn.start), "end": float(turn.end), "speaker": str(speaker)}
        for turn, _, speaker in annotation.itertracks(yield_label=True)
        if float(turn.end) > float(turn.start)
    ]


def _speaker_for_interval(start: float, end: float, turns: list[dict[str, Any]]) -> str:
    best_speaker = "Unknown"
    best_overlap = 0.0
    for turn in turns:
        overlap = max(0.0, min(end, float(turn["end"])) - max(start, float(turn["start"])))
        if overlap > best_overlap:
            best_overlap = overlap
            best_speaker = str(turn["speaker"])
    return best_speaker


def merge_words_with_speakers(
    words: list[dict[str, Any]],
    turns: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Assign each word to its best-overlap speaker and group adjacent turns."""
    merged: list[dict[str, Any]] = []
    for word in words:
        start = float(word.get("start", 0.0))
        end = float(word.get("end", start))
        text = str(word.get("word", word.get("text", ""))).strip()
        if not text or end <= start:
            continue
        speaker = _speaker_for_interval(start, end, turns)
        if merged and merged[-1]["speaker"] == speaker and start - merged[-1]["end"] <= 1.0:
            merged[-1]["end"] = end
            merged[-1]["text"] = (merged[-1]["text"] + " " + text).strip()
        else:
            merged.append({"start": start, "end": end, "speaker": speaker, "text": text})
    return merged


def merge_segments_with_speakers(
    segments: list[dict[str, Any]],
    turns: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Fallback alignment for providers that return segment timestamps only."""
    result = []
    for segment in segments:
        start = float(segment.get("start", 0.0))
        end = float(segment.get("end", start))
        if end <= start:
            continue
        result.append({
            "start": start,
            "end": end,
            "speaker": _speaker_for_interval(start, end, turns),
            "text": str(segment.get("text", "")).strip(),
        })
    return [segment for segment in result if segment["text"]]
