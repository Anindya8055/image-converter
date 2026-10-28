from utils.file_helper import safe_join, sanitize_output_basename


def test_sanitize_output_basename_uses_rename_when_provided():
    assert sanitize_output_basename("My Custom Name", "fallback") == "My_Custom_Name"


def test_sanitize_output_basename_sanitizes_fallback_too():
    """Regression test: the fallback branch must be sanitized identically to the
    rename branch, so the name written to disk matches what safe_join() derives
    when a client later requests the file back (see download 404 bug)."""
    result = sanitize_output_basename("", "images (1)")
    assert result == "images_1"
    assert result == sanitize_output_basename(result, "unused")


def test_sanitize_output_basename_falls_back_when_both_empty():
    assert sanitize_output_basename("", "") == "converted"


def test_safe_join_allows_normal_filename(tmp_path):
    result = safe_join(tmp_path, "output.png")
    assert result.parent == tmp_path.resolve()


def test_safe_join_neutralizes_traversal(tmp_path):
    """secure_filename() strips path separators before the bounds check runs,
    so a traversal payload resolves to a plain filename inside tmp_path rather
    than escaping it."""
    result = safe_join(tmp_path, "../../etc/passwd")
    assert result.parent == tmp_path.resolve()
    assert ".." not in result.name
