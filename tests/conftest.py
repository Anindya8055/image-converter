"""Shared pytest fixtures: an isolated Flask app per test with storage
folders redirected to a temp directory, and clean in-memory registries.
"""
from __future__ import annotations

import io

import pytest
from PIL import Image

import config as config_module
from services import job_service, upload_service


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("FLASK_ENV", "testing")

    testing_config = config_module.TestingConfig
    testing_config.UPLOAD_FOLDER = tmp_path / "uploads"
    testing_config.OUTPUT_FOLDER = tmp_path / "converted"
    testing_config.TEMP_FOLDER = tmp_path / "temp"
    testing_config.LOG_FOLDER = tmp_path / "logs"

    from app import create_app

    flask_app = create_app()
    flask_app.config["WTF_CSRF_ENABLED"] = False
    flask_app.config["RATELIMIT_ENABLED"] = False

    yield flask_app

    job_service._jobs.clear()
    upload_service._registry.clear()
    upload_service._registered_at.clear()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def sample_png_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (300, 200), (255, 0, 0)).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture
def sample_jpeg_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (300, 200), (0, 128, 255)).save(buffer, format="JPEG")
    return buffer.getvalue()
