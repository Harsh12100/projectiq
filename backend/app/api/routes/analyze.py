"""Analysis endpoints: ZIP upload + manual entry.

Analyses run on a bounded thread pool with a hard timeout so a single heavy
upload can never starve the service. Uploaded code is only ever parsed, never
executed.
"""
from __future__ import annotations

import shutil
import tempfile
import concurrent.futures
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from ...core.auth import get_user_id, require_user
from ...core.config import UPLOADS_DIR, get_settings
from ...core.security import check_rate_limit
from ...models.schemas import ManualAnalysisRequest, Project, ProjectCategory, SourceType
from ...analyzers.base import FileNode
from ...services.analysis import retain_files, run_pipeline
from ...services import auto_eval, auto_benchmark
from ...services import supabase_ingest
from ...services.store import get_store
from ...services.zip import ZipValidationError, extract_zip, read_text_files

router = APIRouter(tags=["analyze"])

_analysis_pool = concurrent.futures.ThreadPoolExecutor(
    max_workers=get_settings().max_concurrent_analyses, thread_name_prefix="analysis"
)
_semaphore = None  # lazily created bound to pool size


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _rate_or_429(request: Request) -> None:
    if not check_rate_limit(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Too many requests — please wait a minute and try again.")


def _run_with_timeout(project: Project, files: list[FileNode], root: Path | None, forced_category: str) -> dict:
    """Run the pipeline on the bounded pool with a hard timeout."""
    s = get_settings()
    try:
        future = _analysis_pool.submit(run_pipeline, project, files, root, forced_category)
        analysis = future.result(timeout=s.analysis_timeout_seconds)
    except concurrent.futures.TimeoutError:
        future.cancel()
        raise HTTPException(
            status_code=504,
            detail="This project took too long to analyze. Try again, or upload a smaller archive.",
        )
    retain_files(project.id, files, root)
    return analysis


def _persist_and_analyze(project: Project, files: list[FileNode], root: Path | None, forced_category: str, user_id: str) -> dict:
    store = get_store()
    analysis = _run_with_timeout(project, files, root, forced_category)
    project.category = analysis.detected_category or ProjectCategory.other
    if analysis.code_quality.get("languages"):
        project.languages = analysis.code_quality["languages"]
    project.frameworks = analysis.code_quality.get("frameworks") or []
    project.tech_stack = list(dict.fromkeys((project.tech_stack or []) + project.frameworks))[:12]
    project.metrics_count = len(analysis.metrics)
    project.latest_analysis = analysis
    store.save_project(project, user_id)
    store.save_analysis(analysis, user_id)
    store.log_activity("analysis_completed", {"project": project.name, "analysis_id": analysis.id}, user_id=user_id, project_id=project.id)
    store.log_activity("project_created", {"project": project.name}, user_id=user_id, project_id=project.id)

    # Auto-eval: run the repo's own evaluate.py (if any) and record measured
    # metrics — the "repo do, numbers lo" path. Runs after persistence so a
    # slow eval never blocks analysis itself; metrics merge into the same run.
    # Then auto-benchmark: with NO script at all, evaluate a committed model
    # artifact on a committed dataset, or benchmark a committed dataset —
    # zero user steps either way.
    auto_eval.maybe_auto_eval(project, analysis, user_id, root)
    auto_benchmark.maybe_benchmark(project, analysis, user_id, root)
    project.metrics_count = max(project.metrics_count or 0, len(analysis.metrics))
    store.save_project(project, user_id)
    return {"analysis": analysis, "project": project}


def analyze_zip_payload(project: Project, zip_path: Path, user_id: str) -> dict:
    """Shared post-download path: safe-extract → read files → run pipeline."""
    s = get_settings()
    try:
        result = extract_zip(zip_path, project.id)
    except ZipValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    root = Path(result["root"])
    files_raw = read_text_files(root)
    files = [FileNode(path=f["path"], content=f["content"], ext=Path(f["path"]).suffix.lower()) for f in files_raw]
    # Supabase Connect: pull the user's committed media samples (audio/image
    # class folders) into the analysis root — auto-benchmark then measures
    # them automatically. Gate: only repos that actually work with audio/face
    # media ingest, and the bucket is bound to its owning project. Never
    # fails the analysis; silent when not connected / not eligible.
    try:
        signals = supabase_ingest.modality_signals(
            [f.path for f in files], [f.content for f in files], project.name,
        )
        ingested = supabase_ingest.ingest_media(user_id, root, project.id, project.name, signals)
    except Exception:
        ingested = None
    out = _persist_and_analyze(project, files, root, "auto", user_id)
    if ingested:
        out["supabase_ingest"] = ingested
        out["project"].description = (out["project"].description or "")[:80] + (
            f" · auto-ingested {ingested['files']} samples from connected Supabase storage"
        )
        store = get_store()
        store.save_project(out["project"], user_id)
    out["demo"] = s.demo_mode
    out["extraction"] = {"skipped": result["skipped"], "file_count": result["file_count"]}
    return out


@router.post("/analyze")
async def analyze_zip(
    request: Request,
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    user_id: str | None = Depends(get_user_id),
):
    _rate_or_429(request)
    uid = require_user(user_id)
    s = get_settings()
    if not (file.filename or "").lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Only .zip archives are accepted.")
    payload = await file.read()
    if len(payload) > s.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {s.max_upload_mb} MB limit.")

    store = get_store()
    project = Project(
        name=(name or Path(file.filename or "project").stem or "Uploaded project")[:120],
        description=None,
        source_type=SourceType.zip,
    )

    tmp_dir = Path(tempfile.mkdtemp(prefix="pq_upload_"))
    tmp_zip = tmp_dir / "archive.zip"
    tmp_zip.write_bytes(payload)
    try:
        out = analyze_zip_payload(project, tmp_zip, uid)
        out["project"].description = f"ZIP upload · {out['extraction']['file_count']} files extracted"
        store.save_project(out["project"], uid)
        return out
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@router.post("/analyze/manual")
async def analyze_manual(request: Request, body: ManualAnalysisRequest, user_id: str | None = Depends(get_user_id)):
    _rate_or_429(request)
    uid = require_user(user_id)
    s = get_settings()
    store = get_store()

    project = Project(
        name=body.name,
        description=body.description or None,
        source_type=SourceType.manual,
        github_url=body.github_url,
    )
    if body.stack:
        project.tech_stack = [t.strip() for t in body.stack.split(",") if t.strip()][:12]

    files: list[FileNode] = []
    for cf in (body.code_files or [])[:200]:
        path = cf.get("path", "pasted_code.txt")
        content = cf.get("content", "")
        if content:
            files.append(FileNode(path=path, content=content[:400000], ext=Path(path).suffix.lower() or ".txt"))

    out = _persist_and_analyze(project, files, None, body.category or "auto", uid)
    if not files:
        out["project"].description = (body.description or "Manual entry without code — only user-provided context, nothing measured.")
    store.save_project(out["project"], uid)
    return {**out, "demo": s.demo_mode}
