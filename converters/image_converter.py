"""Raster image conversion engine built on Pillow.

Single responsibility: given source bytes/format and a target format,
produce converted image bytes. No filesystem or HTTP concerns here.
"""
from __future__ import annotations

import io

from PIL import Image

from utils.exceptions import ConversionFailedError, UnsupportedConversionError
from utils.logger import get_logger

logger = get_logger(__name__)

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
    _HEIC_AVAILABLE = True
except ImportError:  # pragma: no cover - optional dependency
    _HEIC_AVAILABLE = False

try:
    import cairosvg

    _SVG_AVAILABLE = True
except ImportError:  # pragma: no cover - optional dependency
    _SVG_AVAILABLE = False

_SAVE_FORMAT = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP", "bmp": "BMP"}

# Formats that do not support transparency; flatten onto white background.
_OPAQUE_FORMATS = {"JPEG", "BMP"}


def _load_image(data: bytes, detected_format: str) -> Image.Image:
    if detected_format == "svg":
        if not _SVG_AVAILABLE:
            raise UnsupportedConversionError("SVG conversion is not available on this server.")
        try:
            png_bytes = cairosvg.svg2png(bytestring=data)
        except Exception as exc:
            raise ConversionFailedError("Unable to rasterize the SVG file.") from exc
        return Image.open(io.BytesIO(png_bytes))

    if detected_format == "heic" and not _HEIC_AVAILABLE:
        raise UnsupportedConversionError("HEIC conversion is not available on this server.")

    try:
        img = Image.open(io.BytesIO(data))
        img.load()
        return img
    except Exception as exc:
        raise ConversionFailedError("Unable to decode the source image.") from exc


def _prepare_for_save(img: Image.Image, target_format: str) -> Image.Image:
    if target_format in _OPAQUE_FORMATS and img.mode in ("RGBA", "LA", "P"):
        background = Image.new("RGB", img.size, (255, 255, 255))
        rgba = img.convert("RGBA")
        background.paste(rgba, mask=rgba.split()[-1])
        return background
    if target_format == "WEBP" and img.mode == "P":
        return img.convert("RGBA")
    if img.mode == "P" and target_format != "WEBP":
        return img.convert("RGBA")
    return img


def convert_image(data: bytes, detected_format: str, output_format: str) -> bytes:
    """Convert raw image bytes from detected_format to output_format.

    output_format is one of: jpg, jpeg, png, webp, bmp.
    """
    output_format = output_format.lower()
    save_format = _SAVE_FORMAT.get(output_format)
    if save_format is None:
        raise UnsupportedConversionError(f"Unsupported output image format: {output_format}")

    img = _load_image(data, detected_format)
    try:
        prepared = _prepare_for_save(img, save_format)
        buffer = io.BytesIO()
        save_kwargs = {"quality": 92} if save_format == "JPEG" else {}
        if save_format == "WEBP":
            save_kwargs["quality"] = 92
        prepared.save(buffer, format=save_format, **save_kwargs)
        return buffer.getvalue()
    except Exception as exc:
        logger.error("Image conversion failed: %s", exc)
        raise ConversionFailedError("Image conversion failed.") from exc
    finally:
        img.close()


def get_image_metadata(data: bytes, detected_format: str) -> tuple[int, int]:
    """Return (width, height) for the given image bytes."""
    img = _load_image(data, detected_format)
    try:
        return img.size
    finally:
        img.close()
