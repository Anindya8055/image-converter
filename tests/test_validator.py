import pytest

from utils.exceptions import EmptyFileError, InvalidFileError
from utils.validator import validate_upload

ALLOWED = frozenset({"png", "jpg", "jpeg", "pdf"})
MAX_PIXELS = 8000 * 8000


def test_valid_png_passes(sample_png_bytes):
    result = validate_upload("photo.png", sample_png_bytes, ALLOWED, MAX_PIXELS)
    assert result.detected_format == "png"
    assert result.extension == "png"


def test_valid_jpeg_passes(sample_jpeg_bytes):
    result = validate_upload("photo.jpg", sample_jpeg_bytes, ALLOWED, MAX_PIXELS)
    assert result.detected_format == "jpeg"


def test_empty_file_rejected():
    with pytest.raises(EmptyFileError):
        validate_upload("empty.png", b"", ALLOWED, MAX_PIXELS)


def test_disallowed_extension_rejected(sample_png_bytes):
    with pytest.raises(InvalidFileError):
        validate_upload("photo.exe", sample_png_bytes, ALLOWED, MAX_PIXELS)


def test_extension_content_mismatch_rejected(sample_png_bytes):
    """A PNG's bytes renamed to .jpg must be rejected (content sniffing)."""
    with pytest.raises(InvalidFileError):
        validate_upload("photo.jpg", sample_png_bytes, ALLOWED, MAX_PIXELS)


def test_garbage_bytes_rejected():
    with pytest.raises(InvalidFileError):
        validate_upload("photo.png", b"not a real image file", ALLOWED, MAX_PIXELS)
