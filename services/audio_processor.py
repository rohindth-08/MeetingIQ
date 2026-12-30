import hashlib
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
        """Convert media to mono 16 kHz WAV with a source-specific cache key."""
        if not input_file_path.exists():
            raise FileNotFoundError(f"File not found: {input_file_path}")
        if input_file_path.stat().st_size == 0:
            raise ValueError("The uploaded audio file is empty. Please select a valid recording.")

        digest = hashlib.sha256()
        with input_file_path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
        cache_key = digest.hexdigest()[:16]
        output_file_path = self.output_dir / f"{input_file_path.stem}_{cache_key}_16k_mono.wav"

        if output_file_path.exists() and output_file_path.stat().st_size > 0:
            return output_file_path

        temporary_output = output_file_path.with_suffix(".tmp.wav")
        try:
            subprocess.run(
                [_ffmpeg_cmd, "-y", "-threads", "0", "-i", str(input_file_path),
                 "-ac", "1", "-ar", "16000", str(temporary_output)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            temporary_output.replace(output_file_path)
            return output_file_path
        except Exception as ffmpeg_error:
            temporary_output.unlink(missing_ok=True)
            print(f"[AudioProcessor] FFmpeg conversion failed ({ffmpeg_error}); trying pydub.")

        try:
            audio = AudioSegment.from_file(str(input_file_path))
            audio = audio.set_channels(1).set_frame_rate(16000)
            audio.export(str(temporary_output), format="wav")
            temporary_output.replace(output_file_path)
            return output_file_path
        except Exception as pydub_error:
            temporary_output.unlink(missing_ok=True)
            raise RuntimeError(
                f"Audio conversion failed: {pydub_error}. Ensure ffmpeg is installed properly."
            ) from pydub_error
