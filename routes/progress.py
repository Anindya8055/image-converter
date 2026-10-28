"""GET /progress/<job_id> - poll conversion job status."""
from __future__ import annotations

from flask import Blueprint, jsonify

from services import job_service

progress_bp = Blueprint("progress", __name__)


@progress_bp.get("/progress/<job_id>")
def get_progress(job_id: str):
    job = job_service.get_job(job_id)
    return jsonify(job.progress())
