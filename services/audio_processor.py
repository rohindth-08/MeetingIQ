import os
import subprocess
from pathlib import Path

from services.env_validator import find_ffmpeg
_ffmpeg_cmd = find_ffmpeg() or "ffmpeg"
_ffprobe_cmd = None
if _ffmpeg_cmd and os.path.isabs(_ffmpeg_cmd):
    bin_dir = os.path.dirname(_ffmpeg_cmd)
    candidate_ffprobe = os.path.join(bin_dir, "ffprobe.exe" if os.name == "nt" else "ffprobe")
    if os.path.exists(candidate_ffprobe):
        _ffprobe_cmd = candidate_ffprobe

from pydub import AudioSegment
if _ffmpeg_cmd:
    AudioSegment.converter = _ffmpeg_cmd
if _ffprobe_cmd:
    AudioSegment.ffprobe = _ffprobe_cmd

class AudioProcessor:
    def __init__(self, output_dir="data/processed"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
    def convert_to_wav(self, input_file_path: Path) -> Path:
        """
        Converts an audio/video file to a 16kHz mono WAV file suitable for Whisper and Pyannote.
        Returns the path to the converted file.
        """
        if not input_file_path.exists():
            raise FileNotFoundError(f"File not found: {input_file_path}")
        if input_file_path.stat().st_size == 0:
            raise ValueError("The uploaded audio file is empty (0 bytes). Please select a valid audio or video recording.")
            
        file_name = input_file_path.stem
        output_file_path = self.output_dir / f"{file_name}_16k_mono.wav"
        
        # If already exists and is non-empty, return it
        if output_file_path.exists() and output_file_path.stat().st_size > 0:
            return output_file_path
            
        # Try direct multi-threaded FFmpeg first for fast C-level execution
        try:
            subprocess.run([
                _ffmpeg_cmd, "-y",
                "-threads", "0",
                "-i", str(input_file_path),
                "-ac", "1",
                "-ar", "16000",
                str(output_file_path)
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return output_file_path
        except Exception as e:
            print(f"[AudioProcessor] Direct FFmpeg conversion failed ({e}), falling back to pydub...")

        try:
            audio = AudioSegment.from_file(str(input_file_path))
            audio = audio.set_channels(1)
            audio = audio.set_frame_rate(16000)
            audio.export(str(output_file_path), format="wav")
            return output_file_path
        except Exception as pydub_err:
            raise RuntimeError(f"Audio conversion failed: {pydub_err}. Ensure ffmpeg is installed properly.")

