"""
Environment & dependency validator for MeetingIQ.

Call validate_dependencies() at startup to verify all required
external dependencies before starting expensive processing.
"""
import os
import shutil
import importlib


def _get_ffmpeg_search_dirs():
    dirs = []
    local_app_data = os.getenv("LOCALAPPDATA", "")
    user_profile = os.getenv("USERPROFILE", "")
    
    if local_app_data:
        dirs.append(os.path.join(local_app_data, "Microsoft", "WinGet", "Links"))
        winget_pkg_dir = os.path.join(local_app_data, "Microsoft", "WinGet", "Packages")
        if os.path.isdir(winget_pkg_dir):
            for root, _, files in os.walk(winget_pkg_dir):
                if "ffmpeg.exe" in files:
                    dirs.append(root)
    if user_profile:
        dirs.append(os.path.join(user_profile, "AppData", "Local", "Microsoft", "WinGet", "Links"))
        
    dirs.extend([
        r"C:\ffmpeg\bin",
        r"C:\Program Files\ffmpeg\bin",
        r"C:\Program Files (x86)\ffmpeg\bin",
        r"C:\ProgramData\chocolatey\bin",
        r"C:\tools\ffmpeg\bin",
    ])
    return dirs


def _ensure_ffmpeg_in_path():
    """
    Extend os.environ["PATH"] with known ffmpeg locations before calling
    shutil.which, so that WinGet-installed ffmpeg is discoverable.
    """
    for d in _get_ffmpeg_search_dirs():
        if os.path.isdir(d) and d not in os.environ.get("PATH", ""):
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")


def find_ffmpeg() -> str | None:
    """Return the absolute path to ffmpeg, or None if not found."""
    _ensure_ffmpeg_in_path()
    return shutil.which("ffmpeg")


def validate_dependencies() -> dict:
    """
    Validate all required external dependencies.

    Returns a dict:
        {
            "ok": bool,              # True if ALL checks pass
            "ffmpeg": str | None,    # Path to ffmpeg, or None
            "openai_key": bool,      # True if OPENAI_API_KEY is set
            "hf_token": bool,        # True if HUGGINGFACE_TOKEN is set
            "errors": [str],         # List of human-readable error messages
        }
    """
    from dotenv import load_dotenv
    load_dotenv()

    errors = []

    # ── FFmpeg ────────────────────────────────────────────────────────────────
    ffmpeg_path = find_ffmpeg()
    if ffmpeg_path is None:
        errors.append(
            "FFmpeg was not found. Please install FFmpeg and restart the terminal.\n"
            "  Install via WinGet:  winget install ffmpeg\n"
            "  Install via Choco:   choco install ffmpeg\n"
            "  Then restart your terminal."
        )

    # ── OpenAI API Key ────────────────────────────────────────────────────────
    openai_key = bool(os.getenv("OPENAI_API_KEY"))
    if not openai_key:
        errors.append("OPENAI_API_KEY is not set. Add it to your .env file.")

    # ── HuggingFace Token ─────────────────────────────────────────────────────
    hf_token = bool(os.getenv("HUGGINGFACE_TOKEN"))
    if not hf_token:
        errors.append("HUGGINGFACE_TOKEN is not set. Add it to your .env file.")

    return {
        "ok": len(errors) == 0,
        "ffmpeg": ffmpeg_path,
        "openai_key": openai_key,
        "hf_token": hf_token,
        "errors": errors,
    }
