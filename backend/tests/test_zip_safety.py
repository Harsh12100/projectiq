"""Security tests for ZIP extraction: path traversal, blocked types, caps."""
import zipfile
from pathlib import Path

import pytest

from app.services.zip import ZipValidationError, extract_zip


def _make_zip(tmp_path: Path, entries: dict[str, bytes]) -> Path:
    zpath = tmp_path / "test.zip"
    with zipfile.ZipFile(zpath, "w") as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return zpath


def test_normal_extraction(tmp_path):
    z = _make_zip(tmp_path, {"project/main.py": b"print('hi')\n", "project/README.md": b"# hi"})
    result = extract_zip(z, "pj_test1")
    assert result["file_count"] == 2
    # single-root zips (incl. GitHub zipballs) are flattened to the extraction root
    assert "main.py" in result["files"] and "README.md" in result["files"]


def test_zip_slip_rejected(tmp_path):
    z = _make_zip(tmp_path, {"../evil.py": b"evil"})
    result = extract_zip(z, "pj_test2")
    # evil file must NOT exist outside the sandbox dir
    assert all(".." not in f for f in result["files"])
    assert not (tmp_path / "evil.py").exists()
    assert Path(result["root"]) not in [tmp_path]


def test_absolute_path_rejected(tmp_path):
    z = _make_zip(tmp_path, {"/etc/passwd_pwn": b"x"})
    result = extract_zip(z, "pj_test3")
    assert result["file_count"] == 0  # skipped


def test_executable_blocked(tmp_path):
    z = _make_zip(tmp_path, {"run.exe": b"MZ", "run.bat": b"@echo off"})
    result = extract_zip(z, "pj_test4")
    assert result["file_count"] == 0
    assert len(result["skipped"]) == 2


def test_github_style_nested_root_is_flattened(tmp_path):
    """GitHub zipball (owner-repo-sha/ prefix) extracts with evaluate.py at root."""
    import io
    import zipfile
    from app.services.zip import extract_zip, read_text_files

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("Harsh12100-upastithi-ed96db8/evaluate.py", "print('accuracy: 0.67')\n")
        zf.writestr("Harsh12100-upastithi-ed96db8/requirements.txt", "numpy\n")
        zf.writestr("Harsh12100-upastithi-ed96db8/src/main.py", "x = 1\n")
    zp = tmp_path / "ball.zip"
    zp.write_bytes(buf.getvalue())

    res = extract_zip(zp, "nestedroot")
    root = Path(res["root"])
    assert (root / "evaluate.py").is_file(), "nested prefix must be stripped"
    assert (root / "src" / "main.py").is_file()
    assert res["file_count"] == 3

    from app.services.auto_eval import find_eval_script
    assert find_eval_script(root) is not None, "auto-eval must find the script now"

    # mixed roots (no single prefix) stay untouched
    buf2 = io.BytesIO()
    with zipfile.ZipFile(buf2, "w") as zf:
        zf.writestr("a/one.py", "1\n")
        zf.writestr("b/two.py", "2\n")
    zp2 = tmp_path / "mixed.zip"
    zp2.write_bytes(buf2.getvalue())
    res2 = extract_zip(zp2, "mixedroot")
    assert (Path(res2["root"]) / "a" / "one.py").is_file()
    assert (Path(res2["root"]) / "b" / "two.py").is_file()
