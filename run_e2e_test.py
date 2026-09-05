import json
import sys
import os
from pathlib import Path

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from services.env_validator import find_ffmpeg
find_ffmpeg()

from services.audio_processor import AudioProcessor
from services.transcription_service import TranscriptionService
from services.diarization_service import DiarizationService
from services.transcript_merger import TranscriptMerger
from services.llm_service import LLMService

import time

def main():
    input_file = Path("mock_meeting.mp3")
    if not input_file.exists():
        print("Run generate_test_audio.py first to create mock_meeting.mp3")
        return
        
    print(f"=== Starting Ultra-Fast E2E Test on {input_file} ===")
    t0 = time.time()
    
    # 1. Process
    processor = AudioProcessor()
    wav_path = processor.convert_to_wav(input_file)
    t_audio = time.time()
    print(f"[OK] Processed audio saved to {wav_path} ({t_audio - t0:.2f}s)")
    
    # 2. Transcribe (Ultra Fast: tiny model + greedy decoding + language=en)
    transcriber = TranscriptionService("tiny", language="en", fast_mode=True)
    whisper_segments = transcriber.transcribe(wav_path, language="en", fast_mode=True)
    t_transcribe = time.time()
    print(f"[OK] Transcription complete ({t_transcribe - t_audio:.2f}s):")
    for w in whisper_segments:
        print(f"   [{w['start']:.1f}-{w['end']:.1f}] {w['text']}")
        
    # 3. Diarize (Fast Mode: enable_pyannote=False)
    diarizer = DiarizationService(enable_pyannote=False)
    diarization_segments = diarizer.diarize(wav_path, enable_pyannote=False)
    t_diarize = time.time()
    print(f"[OK] Fast Diarization complete ({t_diarize - t_transcribe:.2f}s). Speakers found:")
    speakers = set(d["speaker"] for d in diarization_segments)
    print(f"   {speakers}")
    
    # 4. Merge
    merger = TranscriptMerger()
    master = merger.merge(whisper_segments, diarization_segments)
    formatted = merger.format_for_llm(master)
    print("[OK] Merged Transcript:")
    print("-" * 20)
    print(formatted)
    print("-" * 20)
    
    # 5. LLM (gpt-4o-mini)
    llm = LLMService(default_model="gpt-4o-mini")
    results = llm.analyze_meeting(formatted, model_name="gpt-4o-mini")
    t_llm = time.time()
    print(f"[OK] LLM Output ({t_llm - t_diarize:.2f}s):")
    print(json.dumps(results, indent=2))
    
    t_total = time.time() - t0
    print(f"\n[FAST MODE] TOTAL ANALYSIS TIME: {t_total:.2f} seconds!")
    print("=== E2E Test Complete ===")


if __name__ == "__main__":
    main()

