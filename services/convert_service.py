"""Conversion orchestration: turns validated uploads into output files.

Runs the actual conversion work on a background thread so the /convert
request returns immediately with a job_id; the frontend polls /progress.
"""
from __future__ import annotations

import threading

from config import Config
from converters.conversion_matrix import assert_conversion_supported, normalize_output_format
from converters.image_converter import convert_image
from converters.pdf_converter import image_to_pdf, pdf_to_images
from models.schemas import ConversionJob, FileConversionResult, JobStatus
from services import job_service
from services.upload_service import get_uploaded_file
from utils.exceptions import AppError
from utils.file_helper import ensure_dir, sanitize_output_basename, strip_extension
from utils.logger import get_logger

logger = get_logger(__name__)


def start_conversion_job(
    file_ids: list[str],
    output_format: str,
    rename_map: dict[str, str] | None,
    config: type[Config],
) -> ConversionJob:
    output_format = normalize_output_format(output_format)
    rename_map = rename_map or {}
    pending_results: list[FileConversionResult] = []
    uploaded_lookup = {}

    for file_id in file_ids:
        uploaded = get_uploaded_file(file_id)
        if uploaded is None:
            raise AppError(f"Uploaded file '{file_id}' not found or has expired.", status_code=404)
        assert_conversion_supported(uploaded.detected_format, output_format)
        uploaded_lookup[file_id] = uploaded
        pending_results.append(
            FileConversionResult(file_id=file_id, original_filename=uploaded.original_filename)
        )

    job = job_service.create_job(output_format, pending_results)
    output_dir = config.OUTPUT_FOLDER / job.job_id
    ensure_dir(output_dir)

    thread = threading.Thread(
        target=_run_conversion,
        args=(job.job_id, uploaded_lookup, output_format, rename_map, output_dir),
        daemon=True,
    )
    thread.start()
    return job


def _run_conversion(job_id, uploaded_lookup, output_format, rename_map, output_dir) -> None:
    job_service.update_job_status(job_id, JobStatus.CONVERTING)

    for file_id, uploaded in uploaded_lookup.items():
        try:
            data = uploaded.storage_path.read_bytes()
            base_name = sanitize_output_basename(
                rename_map.get(file_id, ""), strip_extension(uploaded.original_filename)
            )

            if uploaded.detected_format == "pdf" and output_format in ("jpg", "jpeg", "png"):
                pages = pdf_to_images(data, output_format)
                if len(pages) == 1:
                    output_filename = f"{base_name}.{_ext(output_format)}"
                    (output_dir / output_filename).write_bytes(pages[0])
                else:
                    output_filename = f"{base_name}.zip"
                    _write_pages_as_zip(output_dir / output_filename, base_name, pages, output_format)
            elif output_format == "pdf":
                pdf_bytes = image_to_pdf(data, uploaded.detected_format)
                output_filename = f"{base_name}.pdf"
                (output_dir / output_filename).write_bytes(pdf_bytes)
            else:
                converted = convert_image(data, uploaded.detected_format, output_format)
                output_filename = f"{base_name}.{_ext(output_format)}"
                (output_dir / output_filename).write_bytes(converted)

            output_path = output_dir / output_filename
            job_service.update_file_result(
                job_id,
                file_id,
                status=JobStatus.COMPLETED,
                output_filename=output_filename,
                output_path=output_path,
                size_bytes=output_path.stat().st_size,
            )
        except AppError as exc:
            logger.error("Conversion failed for %s: %s", uploaded.original_filename, exc.message)
            job_service.update_file_result(job_id, file_id, status=JobStatus.FAILED, error=exc.message)
        except Exception as exc:  # noqa: BLE001 - must never crash the worker thread
            logger.error("Unexpected conversion error for %s: %s", uploaded.original_filename, exc)
            job_service.update_file_result(
                job_id, file_id, status=JobStatus.FAILED, error="Conversion failed unexpectedly."
            )

    job_service.update_job_status(job_id, JobStatus.COMPLETED)


def _ext(output_format: str) -> str:
    return "jpg" if output_format == "jpeg" else output_format


def _write_pages_as_zip(zip_path, base_name: str, pages: list[bytes], output_format: str) -> None:
    import zipfile

    ext = _ext(output_format)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for index, page_bytes in enumerate(pages, start=1):
            zf.writestr(f"{base_name}_page{index}.{ext}", page_bytes)
