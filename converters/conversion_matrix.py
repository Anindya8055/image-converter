"""Declarative table of supported input->output conversion pairs.

Adding a new supported pair is a one-line change here rather than a new
branch buried in service logic. Formats are canonical lowercase names as
produced by utils.validator (e.g. "jpeg", "png", "pdf").
"""
from __future__ import annotations

from utils.exceptions import UnsupportedConversionError

SUPPORTED_CONVERSIONS: dict[str, set[str]] = {
    "jpeg": {"png", "webp", "bmp", "pdf"},
    "png": {"jpg", "jpeg", "webp", "bmp", "pdf"},
    "bmp": {"png", "jpg", "jpeg", "webp", "pdf"},
    "gif": {"png", "jpg", "jpeg", "webp", "pdf"},
    "tiff": {"jpg", "jpeg", "png", "webp", "pdf"},
    "webp": {"png", "jpg", "jpeg", "bmp", "pdf"},
    "ico": {"png", "jpg", "jpeg", "bmp"},
    "svg": {"png", "jpg", "jpeg", "webp", "pdf"},
    "heic": {"png", "jpg", "jpeg", "webp", "pdf"},
    "pdf": {"jpg", "jpeg", "png"},
}

# Normalize jpg/jpeg as equivalent when validating output targets.
_OUTPUT_ALIASES = {"jpg": "jpeg"}


def normalize_output_format(output_format: str) -> str:
    fmt = output_format.lower().lstrip(".")
    return _OUTPUT_ALIASES.get(fmt, fmt)


def is_conversion_supported(input_format: str, output_format: str) -> bool:
    output_format = normalize_output_format(output_format)
    targets = SUPPORTED_CONVERSIONS.get(input_format, set())
    normalized_targets = {normalize_output_format(t) for t in targets}
    return output_format in normalized_targets


def assert_conversion_supported(input_format: str, output_format: str) -> None:
    if not is_conversion_supported(input_format, output_format):
        raise UnsupportedConversionError(
            f"Conversion from '{input_format}' to '{output_format}' is not supported."
        )
