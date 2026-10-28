"""Download orchestration: fetch a single converted file or bundle a job's
completed outputs into a streamed ZIP.
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

from config import Config
from models.schemas import JobStatus
from services import job_service
from utils.exceptions import AppError
from utils.file_helper import safe_join


def get_output_file_path(job_id: str, filename: str, config: type[Config]) -> Path:
    job = job_service.get_job(job_id)
    match = next((r for r in job.results if r.output_filename == filename), None)
    if match is None or match.status != JobStatus.COMPLETED:
        raise AppError("Requested output file not found.", status_code=404)

    job_output_dir = config.OUTPUT_FOLDER / job_id
    path = safe_join(job_output_dir, filename)
    if not path.exists():
        raise AppError("Requested output file no longer exists.", status_code=404)
    return path


def build_job_zip(job_id: str, config: type[Config]) -> io.BytesIO:
    job = job_service.get_job(job_id)
    completed = [r for r in job.results if r.status == JobStatus.COMPLETED and r.output_path]
    if not completed:
        raise AppError("No completed files are available to download.", status_code=404)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for result in completed:
            if result.output_path and result.output_path.exists():
                zf.write(result.output_path, arcname=result.output_filename)
    buffer.seek(0)
    return buffer
