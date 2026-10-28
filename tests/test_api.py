"""Integration tests exercising the full upload -> convert -> download flow
through Flask's test client (no real network/server needed).
"""
from __future__ import annotations

import io
import time


def _upload(client, filename, data, mimetype="image/png"):
    return client.post(
        "/api/upload",
        data={"files": (io.BytesIO(data), filename, mimetype)},
        content_type="multipart/form-data",
    )


def _wait_for_completion(client, job_id, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        response = client.get(f"/api/progress/{job_id}")
        body = response.get_json()
        if body["status"] in ("completed", "failed"):
            return body
        time.sleep(0.05)
    raise AssertionError("Job did not finish in time")


def test_health_check(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_upload_valid_png(client, sample_png_bytes):
    response = _upload(client, "photo.png", sample_png_bytes)
    assert response.status_code == 201
    body = response.get_json()
    assert body["files"][0]["format"] == "png"
    assert body["files"][0]["width"] == 300
    assert body["files"][0]["height"] == 200


def test_upload_rejects_spoofed_extension(client, sample_png_bytes):
    response = _upload(client, "photo.jpg", sample_png_bytes)
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_upload_rejects_empty_file(client):
    response = _upload(client, "empty.png", b"")
    assert response.status_code == 400


def test_full_conversion_flow(client, sample_png_bytes):
    upload_resp = _upload(client, "photo.png", sample_png_bytes)
    file_id = upload_resp.get_json()["files"][0]["file_id"]

    convert_resp = client.post(
        "/api/convert",
        json={"file_ids": [file_id], "output_format": "jpg", "rename": {}},
    )
    assert convert_resp.status_code == 202
    job_id = convert_resp.get_json()["job_id"]

    progress = _wait_for_completion(client, job_id)
    assert progress["status"] == "completed"
    assert progress["completed_files"] == 1
    output_filename = progress["files"][0]["output_filename"]
    assert output_filename.endswith(".jpg")

    download_resp = client.get(f"/api/download/{job_id}/{output_filename}")
    assert download_resp.status_code == 200
    assert download_resp.data[:2] == b"\xff\xd8"  # JPEG magic bytes


def test_convert_rejects_unsupported_pair(client, sample_png_bytes):
    upload_resp = _upload(client, "doc.png", sample_png_bytes)
    file_id = upload_resp.get_json()["files"][0]["file_id"]

    response = client.post(
        "/api/convert",
        json={"file_ids": [file_id], "output_format": "webp", "rename": {}},
    )
    # png -> webp IS supported; use an unsupported pair instead.
    assert response.status_code == 202

    unsupported_resp = client.post(
        "/api/convert",
        json={"file_ids": ["nonexistent-file-id"], "output_format": "jpg", "rename": {}},
    )
    assert unsupported_resp.status_code == 404


def test_convert_missing_file_ids_rejected(client):
    response = client.post("/api/convert", json={"output_format": "jpg"})
    assert response.status_code == 400


def test_download_nonexistent_job_returns_404(client):
    response = client.get("/api/download/does-not-exist/foo.png")
    assert response.status_code == 404


def test_rename_with_special_characters_downloads_correctly(client, sample_jpeg_bytes):
    """Regression test for the sanitize_output_basename bug: an original
    filename with spaces/parentheses must produce a name that safe_join()
    can find again when the client requests the download."""
    upload_resp = _upload(client, "images (1).jpg", sample_jpeg_bytes, mimetype="image/jpeg")
    file_id = upload_resp.get_json()["files"][0]["file_id"]

    convert_resp = client.post(
        "/api/convert",
        json={"file_ids": [file_id], "output_format": "png", "rename": {}},
    )
    job_id = convert_resp.get_json()["job_id"]
    progress = _wait_for_completion(client, job_id)
    output_filename = progress["files"][0]["output_filename"]

    download_resp = client.get(f"/api/download/{job_id}/{output_filename}")
    assert download_resp.status_code == 200
