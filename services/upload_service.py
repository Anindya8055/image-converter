"""Upload orchestration: validate incoming files, persist them safely,
and register their metadata so later /convert requests can reference
them by file_id.
"""
from __future__ import annotations

import threading
import time
import uuid
from pathlib import Path

from werkzeug.datastructures import FileStorage

from config import Config
from converters.image_converter import get_image_metadata
from models.schemas import UploadedFile
from utils.exceptions import FileTooLargeError, InvalidFileError
from utils.file_helper import build_storage_name, ensure_dir, human_readable_size, remove_file
from utils.logger import get_logger
from utils.validator import validate_upload

logger = get_logger(__name__)

# file_id -> UploadedFile, guarded by _lock. Mirrors job_service's pattern;
# swap for Redis/SQLite if this needs to survive process restarts.
_registry: dict[str, UploadedFile] = {}
_registered_at: dict[str, float] = {}
_lock = threading.Lock()

REGISTRY_TTL_SECONDS = 60 * 60


def _register(uploaded: UploadedFile) -> None:
    with _lock:
        _registry[uploaded.file_id] = uploaded
        _registered_at[uploaded.file_id] = time.time()


def get_uploaded_file(file_id: str) -> UploadedFile | None:
    with _lock:
        return _registry.get(file_id)


def discard_uploaded_file(file_id: str) -> None:
    with _lock:
        uploaded = _registry.pop(file_id, None)
        _registered_at.pop(file_id, None)
    if uploaded is not None:
        remove_file(uploaded.storage_path)


def prune_expired_uploads() -> int:
    cutoff = time.time() - REGISTRY_TTL_SECONDS
    with _lock:
        expired = [fid for fid, ts in _registered_at.items() if ts < cutoff]
        removed = []
        for fid in expired:
            removed.append(_registry.pop(fid, None))
            _registered_at.pop(fid, None)
    for uploaded in removed:
        if uploaded is not None:
            remove_file(uploaded.storage_path)
    return len(expired)


def save_uploaded_files(files: list[FileStorage], config: type[Config]) -> list[UploadedFile]:
    """Validate and persist a batch of uploaded files. Raises on the first invalid file."""
    if not files:
        raise InvalidFileError("No files were uploaded.")
    if len(files) > config.MAX_FILES_PER_BATCH:
        raise FileTooLargeError(
            f"Too many files in one batch (max {config.MAX_FILES_PER_BATCH})."
        )

    session_dir = config.UPLOAD_FOLDER / uuid.uuid4().hex
    ensure_dir(session_dir)

    results: list[UploadedFile] = []
    for file_storage in files:
        data = file_storage.read()
        if len(data) > config.MAX_CONTENT_LENGTH:
            raise FileTooLargeError(
                f"'{file_storage.filename}' exceeds the maximum upload size "
                f"({config.MAX_UPLOAD_SIZE_MB} MB)."
            )

        validation = validate_upload(
            file_storage.filename or "unnamed",
            data,
            config.ALLOWED_INPUT_EXTENSIONS,
            config.MAX_IMAGE_PIXELS,
        )

        storage_name, ext = build_storage_name(file_storage.filename or "unnamed")
        storage_path = session_dir / storage_name
        storage_path.write_bytes(data)

        width = height = None
        if validation.detected_format not in ("pdf", "svg"):
            try:
                width, height = get_image_metadata(data, validation.detected_format)
            except Exception:
                logger.warning("Could not read dimensions for %s", file_storage.filename)

        uploaded = UploadedFile(
            file_id=uuid.uuid4().hex,
            original_filename=file_storage.filename or "unnamed",
            storage_filename=storage_name,
            storage_path=storage_path,
            extension=ext,
            detected_format=validation.detected_format,
            size_bytes=len(data),
            width=width,
            height=height,
        )
        _register(uploaded)
        results.append(uploaded)
        logger.info(
            "Uploaded file stored: %s (%s, %s)",
            uploaded.original_filename,
            uploaded.detected_format,
            human_readable_size(uploaded.size_bytes),
        )

    return results
