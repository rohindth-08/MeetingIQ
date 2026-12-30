import pytest
import os
import json
import numpy as np
from pathlib import Path
from services.audio_processor import AudioProcessor
from services.transcript_merger import TranscriptMerger
from services.analytics_service import AnalyticsService
from services.database_service import DatabaseService

@pytest.fixture
def temp_db(tmp_path):
    db_file = tmp_path / "test_meetings.db"
    return DatabaseService(db_path=str(db_file))

def test_transcript_merger():
    merger = TranscriptMerger()
    whisper_segments = [
        {"start": 0.0, "end": 5.0, "text": "Hello world."},
        {"start": 6.0, "end": 10.0, "text": "Testing speaker diarization."}
    ]
    diarization_segments = [
        {"start": 0.0, "end": 5.5, "speaker": "SPEAKER_01"},
        {"start": 5.8, "end": 10.5, "speaker": "SPEAKER_02"}
    ]
    
    master = merger.merge(whisper_segments, diarization_segments)
    assert len(master) == 2
    assert master[0]["speaker"] == "SPEAKER_01"
    assert master[1]["speaker"] == "SPEAKER_02"
    
    formatted = merger.format_for_llm(master)
    assert "[00:00] SPEAKER_01:" in formatted
    assert "Hello world." in formatted

def test_analytics_service():
    analytics = AnalyticsService()
    master = [
        {"speaker": "SPEAKER_01", "start": 0.0, "end": 10.0, "text": "First segment"},
        {"speaker": "SPEAKER_02", "start": 10.0, "end": 20.0, "text": "Second segment"},
        {"speaker": "SPEAKER_01", "start": 20.0, "end": 30.0, "text": "Third segment"}
    ]
    stats = analytics.calculate_speaker_stats(master)
    assert stats["total_duration_sec"] == 30.0
    speaker_list = stats["speaker_stats"]
    assert len(speaker_list) == 2
    # SPEAKER_01 has 20s talk time (66.7%), SPEAKER_02 has 10s (33.3%)
    spk1 = next(s for s in speaker_list if s["speaker"] == "SPEAKER_01")
    assert spk1["talk_time_sec"] == 20.0
    assert spk1["turns"] == 2

def test_database_service(temp_db):
    meetings = temp_db.get_all_meetings()
    assert len(meetings) == 0
    
    analysis = {
        "summary": "Test meeting summary",
        "decisions": [{"decision": "Deploy feature"}],
        "action_items": [{"task": "Write unit tests", "owner": "Nikhil"}]
    }
    speaker_stats = {"total_duration_sec": 30.0, "speaker_stats": [{"speaker": "SPEAKER_01", "talk_time_sec": 30.0}]}
    master_transcript = [{"speaker": "SPEAKER_01", "start": 0.0, "end": 30.0, "text": "Test transcript"}]
    
    meeting_id = temp_db.save_meeting(
        filename="test.mp3",
        duration=30.0,
        analysis=analysis,
        speaker_stats=speaker_stats,
        master_transcript=master_transcript
    )
    assert meeting_id > 0
    
    saved = temp_db.get_meeting(meeting_id)
    assert saved["filename"] == "test.mp3"
    assert saved["summary"] == "Test meeting summary"
    assert len(saved["raw_analysis"]["decisions"]) == 1
    
    global_stats = temp_db.get_global_stats()
    assert global_stats["meetings"] == 1
    assert global_stats["actions"] == 1
    assert global_stats["decisions"] == 1

    # Test updating analysis with key_notes
    analysis["key_notes"] = [
        {"topic": "Product Launch", "point": "Target launch is Q3.", "timestamp": "00:10"}
    ]
    temp_db.update_meeting_analysis(meeting_id, analysis)
    updated = temp_db.get_meeting(meeting_id)
    assert len(updated["raw_analysis"]["key_notes"]) == 1
    assert updated["raw_analysis"]["key_notes"][0]["topic"] == "Product Launch"

def test_key_notes_extractive_fallback():
    from services.llm_service import LLMService
    # Create LLMService or test fallback method directly
    llm = LLMService.__new__(LLMService)
    sample_transcript = """MEETING TRANSCRIPT

[00:04] SPEAKER_01:
Good morning everyone. Today we are reviewing the project timeline and roadmap.

[00:18] SPEAKER_02:
The backend architecture is complete. We need two more weeks for frontend tests.

[00:35] SPEAKER_01:
Sounds great. Let's aim for beta release by the end of next month.
"""
    notes = llm._generate_extractive_fallback_notes(sample_transcript)
    assert len(notes) > 0
    assert any("SPEAKER_01" in n["topic"] or "SPEAKER_02" in n["topic"] for n in notes)
    assert all("point" in n and "timestamp" in n for n in notes)



def test_transcript_merger_marks_speaker_unknown_without_diarization():
    merger = TranscriptMerger()
    master = merger.merge(
        [{"start": 0.0, "end": 2.0, "text": "A short utterance."}],
        [],
    )
    assert master[0]["speaker"] == "Unknown"


def test_analytics_does_not_double_count_overlapping_intervals():
    transcript = [
        {"speaker": "SPEAKER_01", "start": 0.0, "end": 10.0, "text": "A"},
        {"speaker": "SPEAKER_01", "start": 5.0, "end": 15.0, "text": "B"},
        {"speaker": "SPEAKER_02", "start": 12.0, "end": 20.0, "text": "C"},
    ]
    stats = AnalyticsService.calculate_speaker_stats(transcript)
    assert stats["total_duration_sec"] == 20.0
    speaker_one = next(item for item in stats["speaker_stats"] if item["speaker"] == "SPEAKER_01")
    assert speaker_one["talk_time_sec"] == 15.0
    assert speaker_one["turns"] == 2
