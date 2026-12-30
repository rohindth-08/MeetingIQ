import os
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
from urllib.parse import unquote
from uuid import uuid4

from fastapi import HTTPException, Request
from python_multipart.exceptions import MultipartParseError
from python_multipart.multipart import MultipartParser, parse_options_header
from starlette.requests import ClientDisconnect

ALLOWED_EXTENSIONS = {".wav", ".mp3", ".m4a", ".mp4", ".mpeg", ".mpga", ".webm", ".ogg"}
MULTIPART_OVERHEAD_ALLOWANCE = 1024 * 1024  # 1 MiB for multipart headers/boundaries
WRITE_BUFFER_BYTES = 1024 * 1024  # 1 MiB disk write buffer
MAX_NON_FILE_FIELD_BYTES = 64 * 1024


@dataclass(frozen=True)
class SavedUpload:
    meeting_id: str
    original_name: str
    content_type: str | None
    stored_path: Path
    file_size: int


class _UploadAbort(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _format_limit(num_bytes: int) -> str:
    gib = 1024 * 1024 * 1024
    mib = 1024 * 1024
    if num_bytes >= gib and num_bytes % gib == 0:
        return f"{num_bytes // gib} GB"
    if num_bytes >= mib and num_bytes % mib == 0:
        return f"{num_bytes // mib} MB"
    return f"{num_bytes:,} bytes"


def _extract_filename(options: dict[bytes, bytes]) -> str | None:
    raw_name = options.get(b"filename")
    if raw_name is not None:
        decoded = raw_name.decode("utf-8", errors="replace").strip()
        if decoded:
            return Path(decoded).name

    raw_ext = options.get(b"filename*")
    if raw_ext is not None:
        ext_value = raw_ext.decode("latin-1", errors="replace").strip()
        # RFC 5987 format: charset'lang'percent-encoded-value
        parts = ext_value.split("'", 2)
        if len(parts) == 3:
            charset = parts[0] or "utf-8"
            decoded = unquote(parts[2], encoding=charset, errors="replace").strip()
            if decoded:
                return Path(decoded).name
    return None


def _parse_content_length(request: Request) -> int | None:
    header = request.headers.get("content-length")
    if not header:
        return None
    try:
        value = int(header)
    except ValueError:
        return None
    return value if value >= 0 else None


async def stream_upload_to_disk(
    request: Request,
    *,
    upload_dir: Path,
    max_upload_bytes: int,
    field_name: str = "file",
) -> SavedUpload:
    """Stream a single multipart file upload directly to disk with bounded memory.

    Writes directly to ``<upload_dir>/<id><ext>.part`` without buffering the full
    request in RAM or Starlette's SpooledTemporaryFile, then atomically renames it
    to ``<upload_dir>/<id><ext>`` once the complete stream is validated.
    """
    raw_content_type = request.headers.get("content-type", "")
    media_type, ct_options = parse_options_header(raw_content_type.encode("latin-1"))
    if media_type.lower() != b"multipart/form-data":
        raise HTTPException(400, "Expected multipart/form-data upload.")

    boundary = ct_options.get(b"boundary")
    if not boundary:
        raise HTTPException(400, "Missing multipart boundary in Content-Type header.")

    content_length = _parse_content_length(request)
    if content_length is not None and content_length > max_upload_bytes + MULTIPART_OVERHEAD_ALLOWANCE:
        raise HTTPException(
            413,
            f"Recording exceeds the configured upload size limit ({_format_limit(max_upload_bytes)}).",
        )

    meeting_id = str(uuid4())
    limit_label = _format_limit(max_upload_bytes)

    state: dict[str, object] = {
        "headers": {},
        "current_header_field": bytearray(),
        "current_header_value": bytearray(),
        "is_target_file": False,
        "found_file": False,
        "file_part_ended": False,
        "parser_ended": False,
        "original_name": None,
        "content_type": None,
        "part_path": None,
        "final_path": None,
        "handle": None,
        "file_size": 0,
        "other_field_bytes": 0,
    }

    def close_handle() -> None:
        handle: BinaryIO | None = state["handle"]  # type: ignore[assignment]
        if handle is not None:
            try:
                handle.close()
            finally:
                state["handle"] = None

    def cleanup_files(*, remove_final: bool = True) -> None:
        close_handle()
        part_path: Path | None = state["part_path"]  # type: ignore[assignment]
        if part_path is not None:
            part_path.unlink(missing_ok=True)
        if remove_final:
            final_path: Path | None = state["final_path"]  # type: ignore[assignment]
            if final_path is not None:
                final_path.unlink(missing_ok=True)

    def on_part_begin() -> None:
        state["headers"] = {}
        state["is_target_file"] = False

    def on_header_begin() -> None:
        state["current_header_field"] = bytearray()
        state["current_header_value"] = bytearray()

    def on_header_field(data: bytes, start: int, end: int) -> None:
        buf: bytearray = state["current_header_field"]  # type: ignore[assignment]
        buf.extend(data[start:end])

    def on_header_value(data: bytes, start: int, end: int) -> None:
        buf: bytearray = state["current_header_value"]  # type: ignore[assignment]
        buf.extend(data[start:end])

    def on_header_end() -> None:
        headers: dict[bytes, bytes] = state["headers"]  # type: ignore[assignment]
        key = bytes(state["current_header_field"]).strip().lower()  # type: ignore[arg-type]
        value = bytes(state["current_header_value"]).strip()  # type: ignore[arg-type]
        if key:
            headers[key] = value

    def on_headers_finished() -> None:
        headers: dict[bytes, bytes] = state["headers"]  # type: ignore[assignment]
        disposition = headers.get(b"content-disposition", b"")
        _, disp_options = parse_options_header(disposition)
        name = disp_options.get(b"name", b"").decode("utf-8", errors="replace")
        if name != field_name:
            return

        if state["found_file"]:
            raise _UploadAbort(400, "Only one recording file may be uploaded per request.")

        original_name = _extract_filename(disp_options)
        if not original_name:
            raise _UploadAbort(400, "Uploaded file is missing a filename.")

        extension = Path(original_name).suffix.lower()
        if extension not in ALLOWED_EXTENSIONS:
            raise _UploadAbort(415, "Unsupported recording format.")

        upload_dir.mkdir(parents=True, exist_ok=True)
        final_path = upload_dir / f"{meeting_id}{extension}"
        part_path = upload_dir / f"{meeting_id}{extension}.part"
        handle = part_path.open("xb", buffering=WRITE_BUFFER_BYTES)

        part_content_type = headers.get(b"content-type")
        state["is_target_file"] = True
        state["found_file"] = True
        state["original_name"] = original_name[:255]
        state["content_type"] = (
            part_content_type.decode("latin-1", errors="replace").strip()[:120]
            if part_content_type
            else None
        )
        state["part_path"] = part_path
        state["final_path"] = final_path
        state["handle"] = handle

    def on_part_data(data: bytes, start: int, end: int) -> None:
        length = end - start
        if length <= 0:
            return
        if not state["is_target_file"]:
            other = int(state["other_field_bytes"]) + length  # type: ignore[arg-type]
            if other > MAX_NON_FILE_FIELD_BYTES:
                raise _UploadAbort(400, "Unexpected form data exceeds allowed size.")
            state["other_field_bytes"] = other
            return

        new_size = int(state["file_size"]) + length  # type: ignore[arg-type]
        if new_size > max_upload_bytes:
            raise _UploadAbort(
                413,
                f"Recording exceeds the configured upload size limit ({limit_label}).",
            )
        handle: BinaryIO | None = state["handle"]  # type: ignore[assignment]
        if handle is None:
            raise _UploadAbort(500, "Upload storage handle was not initialized.")
        handle.write(memoryview(data)[start:end])
        state["file_size"] = new_size

    def on_part_end() -> None:
        if state["is_target_file"]:
            close_handle()
            state["file_part_ended"] = True
            state["is_target_file"] = False

    def on_end() -> None:
        state["parser_ended"] = True

    parser = MultipartParser(
        boundary,
        callbacks={
            "on_part_begin": on_part_begin,
            "on_header_begin": on_header_begin,
            "on_header_field": on_header_field,
            "on_header_value": on_header_value,
            "on_header_end": on_header_end,
            "on_headers_finished": on_headers_finished,
            "on_part_data": on_part_data,
            "on_part_end": on_part_end,
            "on_end": on_end,
        },
        max_size=max_upload_bytes + MULTIPART_OVERHEAD_ALLOWANCE,
    )

    try:
        async for chunk in request.stream():
            if chunk:
                parser.write(chunk)
        parser.finalize()
    except _UploadAbort as exc:
        cleanup_files()
        raise HTTPException(exc.status_code, exc.detail) from exc
    except ClientDisconnect as exc:
        cleanup_files()
        raise HTTPException(499, "Upload was cancelled before completion.") from exc
    except MultipartParseError as exc:
        cleanup_files()
        if "max" in str(exc).lower() or "size" in str(exc).lower():
            raise HTTPException(
                413,
                f"Recording exceeds the configured upload size limit ({limit_label}).",
            ) from exc
        raise HTTPException(400, "Malformed multipart upload.") from exc
    except OSError as exc:
        cleanup_files()
        raise HTTPException(507, "Failed to write uploaded recording to storage.") from exc
    except Exception:
        cleanup_files()
        raise

    if not state["found_file"]:
        cleanup_files()
        raise HTTPException(400, f"Missing '{field_name}' field in upload request.")

    if not state["file_part_ended"] or not state["parser_ended"]:
        cleanup_files()
        raise HTTPException(400, "Incomplete upload received.")

    file_size = int(state["file_size"])  # type: ignore[arg-type]
    if file_size == 0:
        cleanup_files()
        raise HTTPException(400, "The uploaded recording is empty.")

    part_path: Path = state["part_path"]  # type: ignore[assignment]
    final_path: Path = state["final_path"]  # type: ignore[assignment]
    os.replace(part_path, final_path)

    return SavedUpload(
        meeting_id=meeting_id,
        original_name=str(state["original_name"]),
        content_type=state["content_type"],  # type: ignore[arg-type]
        stored_path=final_path,
        file_size=file_size,
    )
