"""Safe ZIP extraction with path-traversal, size, and file-type protection.

Protection model:
  * every member path is resolved and verified to stay inside the target dir
  * symlinks and absolute paths are rejected
  * per-file and total size caps, file-count cap
  * executable extensions are skipped
  * extraction happens in an isolated directory under .data/uploads — code is
    analyzed statically and NEVER executed
"""
from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any

from ..core.config import get_settings, UPLOADS_DIR


class ZipValidationError(Exception):
    pass


def _safe_member_path(target: Path, member_name: str) -> Path | None:
    """Resolve a zip member path; return None if it escapes the target dir."""
    if member_name.startswith("/") or "\\" in member_name and ".." in member_name:
        return None
    # normalize and strip drive letters
    name = member_name.replace("\\", "/").lstrip("/")
    if any(part == ".." for part in name.split("/")):
        return None
    candidate = (target / name).resolve()
    try:
        candidate.relative_to(target.resolve())
    except ValueError:
        return None
    return candidate


def extract_zip(archive_path: Path, project_id: str) -> dict[str, Any]:
    """Extract safely; returns summary {root, files, skipped, secrets_found}."""
    s = get_settings()
    total_bytes = 0
    extracted: list[Path] = []
    skipped: list[str] = []
    target = UPLOADS_DIR / project_id
    target.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(archive_path) as zf:
        names = zf.namelist()
        if len(names) > s.max_files:
            raise ZipValidationError(f"Archive contains too many entries ({len(names)} > {s.max_files}).")

        infos = zf.infolist()
        total_uncompressed = sum(i.file_size for i in infos)
        if total_uncompressed > s.max_total_extracted_mb * 1024 * 1024:
            raise ZipValidationError("Archive expands beyond the total size limit.")

        # detect deeply nested single root ("project-main/") — keep files, note root.
        # GitHub zipballs wrap everything in owner-repo-sha/; strip that prefix so
        # fixed-path lookups (evaluate.py, requirements.txt) resolve at the root.
        # Guard: only a plain, safe single first-segment prefix is stripped —
        # never "", "..", or absolute paths (those keep their original handling).
        file_names = [i.filename.replace("\\", "/") for i in infos if not i.is_dir()]
        strip_prefix = ""
        if file_names:
            first_parts = {n.split("/", 1)[0] for n in file_names}
            if len(first_parts) == 1:
                part = next(iter(first_parts))
                if part not in ("", "..", ".") and all(n.startswith(part + "/") for n in file_names):
                    strip_prefix = part + "/"

        # detect deeply nested single root ("project-main/") — keep files, note root
        for info in infos:
            if info.is_dir():
                continue
            member_name = info.filename
            if strip_prefix and member_name.replace("\\", "/").startswith(strip_prefix):
                member_name = member_name[len(strip_prefix):]
            dest = _safe_member_path(target, member_name)
            if dest is None:
                skipped.append(info.filename)
                continue
            if dest.suffix.lower().lstrip(".") in s.blocked_extension_set:
                skipped.append(info.filename)
                continue
            if info.file_size > s.max_file_size_kb * 1024:
                skipped.append(info.filename)
                continue

            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(dest, "wb") as out:
                remaining = s.max_file_size_kb * 1024
                while True:
                    chunk = src.read(min(65536, remaining))
                    if not chunk:
                        break
                    out.write(chunk)
                    remaining -= len(chunk)
                    total_bytes += len(chunk)
                    if total_bytes > s.max_total_extracted_mb * 1024 * 1024:
                        raise ZipValidationError("Total extracted size exceeded during extraction.")
            extracted.append(dest)

    return {
        "root": str(target),
        "files": [str(p.relative_to(target)) for p in extracted],
        "file_count": len(extracted),
        "skipped": skipped[:50],
        "total_bytes": total_bytes,
    }


def read_text_files(root: Path, limit_kb_per_file: int = 200) -> list[dict[str, str]]:
    """Read small text files for static analysis (never executed)."""
    out: list[dict[str, str]] = []
    if not root.exists():
        return out
    text_exts = {
        ".py", ".js", ".jsx", ".ts", ".tsx", ".json", ".yml", ".yaml", ".toml",
        ".txt", ".md", ".cfg", ".ini", ".sql", ".html", ".css", ".env", ".csv", ".r", ".ipynb",
    }
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.is_symlink():
            continue
        if p.suffix.lower() in text_exts and p.stat().st_size <= limit_kb_per_file * 1024:
            try:
                content = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            out.append({"path": str(p.relative_to(root)), "content": content})
    return out


def delete_extraction(project_id: str) -> None:
    import shutil

    target = UPLOADS_DIR / project_id
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
