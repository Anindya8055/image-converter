"""POST /convert - start a background conversion job for uploaded files."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from config import get_config
from services.convert_service import start_conversion_job
from utils.exceptions import InvalidFileError

convert_bp = Blueprint("convert", __name__)


@convert_bp.post("/convert")
def convert_files():
    payload = request.get_json(silent=True) or {}
    file_ids = payload.get("file_ids")
    output_format = payload.get("output_format")
    rename_map = payload.get("rename") or {}

    if not file_ids or not isinstance(file_ids, list):
        raise InvalidFileError("No files selected for conversion.")
    if not output_format or not isinstance(output_format, str):
        raise InvalidFileError("No output format selected.")
    if not isinstance(rename_map, dict):
        raise InvalidFileError("Invalid rename data.")

    job = start_conversion_job(file_ids, output_format, rename_map, get_config())
    return jsonify({"job_id": job.job_id, "status": job.status.value}), 202
