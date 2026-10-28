"""GET /download/<job_id>/<filename> and /download/<job_id>/zip."""
from __future__ import annotations

from flask import Blueprint, send_file

from config import get_config
from services.download_service import build_job_zip, get_output_file_path

download_bp = Blueprint("download", __name__)


@download_bp.get("/download/<job_id>/zip")
def download_zip(job_id: str):
    buffer = build_job_zip(job_id, get_config())
    return send_file(
        buffer,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"converted_{job_id}.zip",
    )


@download_bp.get("/download/<job_id>/<path:filename>")
def download_file(job_id: str, filename: str):
    path = get_output_file_path(job_id, filename, get_config())
    return send_file(path, as_attachment=True, download_name=path.name)
