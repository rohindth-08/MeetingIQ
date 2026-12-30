from app.services.diarization import (
    merge_segments_with_speakers,
    merge_words_with_speakers,
)


def test_word_alignment_splits_transcript_when_speaker_changes():
    words = [
        {"start": 0.0, "end": 0.3, "word": "Hello"},
        {"start": 0.3, "end": 0.6, "word": "there."},
        {"start": 1.0, "end": 1.3, "word": "Hi"},
    ]
    turns = [
        {"start": 0.0, "end": 0.8, "speaker": "SPEAKER_00"},
        {"start": 0.9, "end": 1.5, "speaker": "SPEAKER_01"},
    ]

    result = merge_words_with_speakers(words, turns)

    assert result == [
        {"start": 0.0, "end": 0.6, "speaker": "SPEAKER_00", "text": "Hello there."},
        {"start": 1.0, "end": 1.3, "speaker": "SPEAKER_01", "text": "Hi"},
    ]


def test_word_without_overlapping_diarization_turn_is_unknown():
    words = [{"start": 4.0, "end": 4.4, "word": "Maybe"}]

    result = merge_words_with_speakers(words, [])

    assert result[0]["speaker"] == "Unknown"


def test_segment_fallback_uses_maximum_speaker_overlap():
    segments = [{"start": 0.0, "end": 2.0, "text": "A complete phrase."}]
    turns = [
        {"start": 0.0, "end": 0.5, "speaker": "SPEAKER_00"},
        {"start": 0.5, "end": 2.0, "speaker": "SPEAKER_01"},
    ]

    result = merge_segments_with_speakers(segments, turns)

    assert result[0]["speaker"] == "SPEAKER_01"
