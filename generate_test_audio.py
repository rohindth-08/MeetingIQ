import os
import sys
import asyncio

sys.path.append(os.path.abspath(os.path.dirname(__file__)))
from services.env_validator import find_ffmpeg
ffmpeg_path = find_ffmpeg()

import edge_tts
from pydub import AudioSegment, utils
if ffmpeg_path:
    AudioSegment.converter = ffmpeg_path
    ffprobe_path = os.path.join(os.path.dirname(ffmpeg_path), "ffprobe.exe")
    if os.path.exists(ffprobe_path):
        AudioSegment.ffprobe = ffprobe_path

async def generate_speech(text, voice, filename):
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(filename)

async def main():
    print("Generating meeting mock audio...")
    
    parts = [
        {"text": "Good morning everyone. Today we'll discuss the mobile application.", "voice": "en-US-GuyNeural", "file": "p1.mp3"},
        {"text": "I think we should complete the design by September 15.", "voice": "en-US-AriaNeural", "file": "p2.mp3"},
        {"text": "I agree. I'll prepare the marketing requirements.", "voice": "en-US-JennyNeural", "file": "p3.mp3"},
        {"text": "Okay. Let's target the product launch for October.", "voice": "en-US-GuyNeural", "file": "p4.mp3"}
    ]
    
    # Generate parts
    for part in parts:
        await generate_speech(part["text"], part["voice"], part["file"])
        
    # Merge using pydub
    combined = AudioSegment.empty()
    for part in parts:
        segment = AudioSegment.from_mp3(part["file"])
        combined += segment
        # add 1 second pause between speakers
        combined += AudioSegment.silent(duration=1000)
        
    # Save combined
    combined.export("mock_meeting.mp3", format="mp3")
    print("Created mock_meeting.mp3")
    
    # Cleanup parts
    for part in parts:
        if os.path.exists(part["file"]):
            os.remove(part["file"])

if __name__ == "__main__":
    asyncio.run(main())
