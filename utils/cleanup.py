"""Scheduled and on-demand cleanup of expired temp/upload/converted data."""
from __future__ import annotations

import time

from config import get_config
from services import job_service, upload_service
from utils.file_helper import remove_dir
from utils.logger import get_logger

logger = get_logger(__name__)


def run_cleanup() -> dict[str, int]:
    """Purge expired upload registrations, expired jobs, and stale output dirs."""
    config = get_config()

    expired_uploads = upload_service.prune_expired_uploads()
    expired_jobs = job_service.prune_expired_jobs()

    cutoff = time.time() - (config.FILE_RETENTION_MINUTES * 60)
    stale_output_dirs = 0
    if config.OUTPUT_FOLDER.exists():
        for entry in config.OUTPUT_FOLDER.iterdir():
            if entry.is_dir() and entry.stat().st_mtime < cutoff:
                remove_dir(entry)
                stale_output_dirs += 1

    stale_upload_dirs = 0
    if config.UPLOAD_FOLDER.exists():
        for entry in config.UPLOAD_FOLDER.iterdir():
            if entry.is_dir() and entry.stat().st_mtime < cutoff:
                remove_dir(entry)
                stale_upload_dirs += 1

    logger.info(
        "Cleanup run: %d expired uploads, %d expired jobs, %d stale output dirs, %d stale upload dirs",
        expired_uploads,
        expired_jobs,
        stale_output_dirs,
        stale_upload_dirs,
    )
    return {
        "expired_uploads": expired_uploads,
        "expired_jobs": expired_jobs,
        "stale_output_dirs": stale_output_dirs,
        "stale_upload_dirs": stale_upload_dirs,
    }
