"""In-memory conversion job registry.

A single-process job store keyed by job_id, guarded by a lock. Sufficient
for a single-worker deployment; if scaled to multiple workers/processes,
swap this module's storage for Redis/SQLite without changing its API.
"""
from __future__ import annotations

import threading
import time
import uuid

from models.schemas import ConversionJob, FileConversionResult, JobStatus
from utils.exceptions import JobNotFoundError

_jobs: dict[str, ConversionJob] = {}
_lock = threading.Lock()

JOB_TTL_SECONDS = 60 * 60  # jobs older than this are eligible for pruning


def create_job(output_format: str, results: list[FileConversionResult]) -> ConversionJob:
    job = ConversionJob(job_id=uuid.uuid4().hex, output_format=output_format, results=results)
    with _lock:
        _jobs[job.job_id] = job
    return job


def get_job(job_id: str) -> ConversionJob:
    with _lock:
        job = _jobs.get(job_id)
    if job is None:
        raise JobNotFoundError("Conversion job not found or has expired.")
    return job


def update_job_status(job_id: str, status: JobStatus, error: str | None = None) -> None:
    with _lock:
        job = _jobs.get(job_id)
        if job is None:
            return
        job.status = status
        if error is not None:
            job.error = error
        job.touch()


def update_file_result(job_id: str, file_id: str, **updates) -> None:
    with _lock:
        job = _jobs.get(job_id)
        if job is None:
            return
        for result in job.results:
            if result.file_id == file_id:
                for key, value in updates.items():
                    setattr(result, key, value)
                break
        job.touch()


def prune_expired_jobs() -> int:
    """Remove jobs older than JOB_TTL_SECONDS. Returns count removed."""
    cutoff = time.time() - JOB_TTL_SECONDS
    with _lock:
        expired = [jid for jid, job in _jobs.items() if job.updated_at < cutoff]
        for jid in expired:
            del _jobs[jid]
    return len(expired)
