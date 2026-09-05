import os
import sys
import traceback
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.append(str(BASE_DIR))

from services.audio_processor import AudioProcessor

def main():
    processor = AudioProcessor()
    upload_dir = BASE_DIR / "data" / "uploads"
    files = list(upload_dir.glob("*.*")) if upload_dir.exists() else []
    file_path = files[0] if files else BASE_DIR / "mock_meeting.mp3"
    
    if not file_path.exists():
        print(f"No audio file found at {file_path}")
        return
        
    try:
        wav_path = processor.convert_to_wav(file_path)
        print(f"Success: Converted to {wav_path}")
    except Exception as e:
        traceback.print_exc()

if __name__ == '__main__':
    main()
