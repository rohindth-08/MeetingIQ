import os
import sys
import subprocess
from pathlib import Path
from dotenv import load_dotenv

from services.env_validator import find_ffmpeg

def check_ffmpeg():
    ffmpeg_path = find_ffmpeg()
    if not ffmpeg_path:
        print("[FAIL] ffmpeg is NOT installed or not in PATH.")
        return False
    try:
        subprocess.run([ffmpeg_path, "-version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        print(f"[OK] ffmpeg is installed and available ({ffmpeg_path}).")
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("[FAIL] ffmpeg command failed.")
        return False

def check_env_vars():
    load_dotenv()
    
    openai_key = os.getenv("OPENAI_API_KEY")
    hf_token = os.getenv("HUGGINGFACE_TOKEN")
    
    keys_valid = True
    
    if not openai_key:
        print("[FAIL] OPENAI_API_KEY is missing or empty in .env")
        keys_valid = False
    else:
        print("[OK] OPENAI_API_KEY is set.")
        
    if not hf_token:
        print("[FAIL] HUGGINGFACE_TOKEN is missing or empty in .env")
        keys_valid = False
    else:
        print("[OK] HUGGINGFACE_TOKEN is set.")
        
    return keys_valid

def check_imports():
    try:
        from services.audio_processor import AudioProcessor
        from services.transcription_service import TranscriptionService
        from services.diarization_service import DiarizationService
        from services.transcript_merger import TranscriptMerger
        from services.llm_service import LLMService
        print("[OK] All service modules imported successfully.")
        return True
    except ImportError as e:
        print(f"[FAIL] Import failed: {e}")
        return False

def main():
    print("=== MeetingIQ Pipeline Validation ===\n")
    
    print("1. Checking Environment Requirements...")
    ffmpeg_ok = check_ffmpeg()
    env_ok = check_env_vars()
    
    print("\n2. Checking Module Imports...")
    imports_ok = check_imports()
    
    print("\n=== Validation Summary ===")
    if ffmpeg_ok and env_ok and imports_ok:
        print("[OK] Pipeline is fully configured and ready to run!")
        print("You can start the app using: streamlit run app/main.py")
    else:
        print("[FAIL] Pipeline configuration is incomplete. Please fix the errors above.")

if __name__ == "__main__":
    main()
