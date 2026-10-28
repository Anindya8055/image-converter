"""PDF conversion engine: image -> PDF and PDF -> image(s)."""
from __future__ import annotations

import io

import fitz  # PyMuPDF
import img2pdf
from PIL import Image

from utils.exceptions import ConversionFailedError
from utils.logger import get_logger

logger = get_logger(__name__)

_RENDER_DPI = 200


def image_to_pdf(data: bytes, detected_format: str) -> bytes:
    """Convert a single image's bytes into a one-page PDF."""
    try:
        if detected_format in ("png", "jpeg"):
            source_bytes = data
        else:
            # Normalize any other raster format to PNG first so img2pdf can read it.
            from converters.image_converter import convert_image

            source_bytes = convert_image(data, detected_format, "png")
        return img2pdf.convert(source_bytes)
    except Exception as exc:
        logger.error("Image-to-PDF conversion failed: %s", exc)
        raise ConversionFailedError("Unable to convert image to PDF.") from exc


def pdf_to_images(data: bytes, output_format: str) -> list[bytes]:
    """Render each page of a PDF to an image, returning one bytes object per page."""
    output_format = output_format.lower()
    pillow_format = "JPEG" if output_format in ("jpg", "jpeg") else output_format.upper()

    try:
        pages: list[bytes] = []
        with fitz.open(stream=data, filetype="pdf") as doc:
            zoom = _RENDER_DPI / 72
            matrix = fitz.Matrix(zoom, zoom)
            for page in doc:
                pix = page.get_pixmap(matrix=matrix)
                img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                buffer = io.BytesIO()
                img.save(buffer, format=pillow_format, quality=92)
                pages.append(buffer.getvalue())
        return pages
    except Exception as exc:
        logger.error("PDF-to-image conversion failed: %s", exc)
        raise ConversionFailedError("Unable to convert PDF to images.") from exc
