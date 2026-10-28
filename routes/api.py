"""Misc API endpoints: health check and manual temp-file purge."""
from __future__ import annotations

from flask import Blueprint, jsonify

from utils.cleanup import run_cleanup

api_bp = Blueprint("api", __name__)


@api_bp.get("/health")
def health():
    return jsonify({"status": "ok"})


@api_bp.post("/delete-temp")
def delete_temp():
    removed = run_cleanup()
    return jsonify({"removed": removed})
