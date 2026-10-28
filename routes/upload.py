"""POST /upload - accept one or more files, validate, and persist them."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from config import get_config
from services.upload_service import save_uploaded_files

upload_bp = Blueprint("upload", __name__)


@upload_bp.post("/upload")
def upload_files():
    files = request.files.getlist("files")
    uploaded = save_uploaded_files(files, get_config())

    return jsonify(
        {
            "files": [
                {
                    "file_id": f.file_id,
                    "filename": f.original_filename,
                    "extension": f.extension,
                    "format": f.detected_format,
                    "size_bytes": f.size_bytes,
                    "width": f.width,
                    "height": f.height,
                }
                for f in uploaded
            ]
        }
    ), 201
