from app.services.rag import _cosine, build_chunks


def test_build_chunks_preserves_time_and_speaker_context():
    chunks = build_chunks([
        {"start": 0.0, "end": 2.0, "speaker": "Speaker 1", "text": "We need a launch plan."},
        {"start": 2.1, "end": 4.0, "speaker": "Speaker 2", "text": "The launch is next Friday."},
    ])
    assert len(chunks) == 1
    assert chunks[0]["start_seconds"] == 0.0
    assert chunks[0]["end_seconds"] == 4.0
    assert chunks[0]["speaker"] == "Speaker 1, Speaker 2"
    assert "next Friday" in chunks[0]["content"]


def test_build_chunks_splits_long_transcript_into_bounded_passages():
    chunks = build_chunks([
        {"start": 0, "end": 2, "speaker": "A", "text": "a" * 900},
        {"start": 3, "end": 5, "speaker": "B", "text": "b" * 900},
    ], max_chars=1000)
    assert len(chunks) == 2
    assert [chunk["chunk_index"] for chunk in chunks] == [0, 1]


def test_cosine_similarity_is_normalized():
    assert _cosine([1.0, 0.0], [1.0, 0.0]) == 1.0
    assert _cosine([1.0, 0.0], [0.0, 1.0]) == 0.0
