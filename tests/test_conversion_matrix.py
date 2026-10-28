import pytest

from converters.conversion_matrix import assert_conversion_supported, is_conversion_supported
from utils.exceptions import UnsupportedConversionError


@pytest.mark.parametrize(
    "input_format,output_format",
    [
        ("jpeg", "png"),
        ("png", "jpg"),
        ("bmp", "webp"),
        ("gif", "png"),
        ("pdf", "jpg"),
        ("tiff", "pdf"),
    ],
)
def test_supported_pairs(input_format, output_format):
    assert is_conversion_supported(input_format, output_format)


@pytest.mark.parametrize(
    "input_format,output_format",
    [
        ("pdf", "webp"),
        ("pdf", "bmp"),
        ("ico", "pdf"),
        ("jpeg", "ico"),
    ],
)
def test_unsupported_pairs(input_format, output_format):
    assert not is_conversion_supported(input_format, output_format)
    with pytest.raises(UnsupportedConversionError):
        assert_conversion_supported(input_format, output_format)
