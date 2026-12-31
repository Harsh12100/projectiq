"""Project CRUD + rerun — every query scoped to the verified owner."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ...core.auth import get_user_id, require_user
from ...core.config import get_settings
from ...services.analysis import has_retained_files, run_pipeline
from ...services import supabase_ingest
from ...services.store import get_store
from ...services.zip import delete_extraction

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("")
def list_projects(user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    store = get_store()
    projects = store.list_projects(uid)
    return {"projects": projects, "demo": get_settings().demo_mode}


@router.get("/{project_id}")
def get_project(project_id: str, user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    store = get_store()
    p = store.get_project(project_id, uid)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found.")
    analyses = store.list_analyses(project_id, uid)
    p.latest_analysis = (analyses or [None])[0]
    p.metrics_count = len(store.list_metrics(analyses[0].id, uid)) if analyses else 0
    p.bullets_count = len(store.list_bullets(project_id, uid))
    return {"project": p, "analyses": analyses}


@router.delete("/{project_id}")
def delete_project(project_id: str, user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    store = get_store()
    p = store.get_project(project_id, uid)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found.")
    delete_extraction(project_id)
    ok = store.delete_project(project_id, uid)
    store.log_activity("project_deleted", {"project": p.name}, user_id=uid, project_id=project_id)
    return {"ok": ok}


@router.post("/{project_id}/rerun")
def rerun_project(project_id: str, user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    store = get_store()
    p = store.get_project(project_id, uid)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found.")
    if not has_retained_files(project_id):
        raise HTTPException(
            status_code=409,
            detail="The original files for this project weren't kept, so it can't be re-analyzed automatically. Add the project again to refresh its analysis.",
        )
    from ...services.analysis import _FILES
    from ...services import auto_benchmark, auto_eval

    files, root = _FILES[project_id]
    analysis = run_pipeline(p, files, root, forced_category="auto")
    # Rerun must include the full auto-measurement pass (same as fresh analyze):
    # re-pull the newest samples for the OWNING project, clean borrowed ones
    # from projects the bucket isn't bound to, then benchmark.
    try:
        signals = supabase_ingest.modality_signals(
            [f.path for f in files], [f.content for f in files], p.name,
        )
        supabase_ingest.cleanup_for(uid, root, p.id)
        supabase_ingest.ingest_media(uid, root, p.id, p.name, signals)
    except Exception:
        pass
    auto_eval.maybe_auto_eval(p, analysis, uid, root)
    auto_benchmark.maybe_benchmark(p, analysis, uid, root)
    store.save_analysis(analysis, uid)
    store.replace_metrics(analysis.id, analysis.metrics, uid)
    p.latest_analysis = analysis
    p.metrics_count = max(p.metrics_count or 0, len(analysis.metrics))
    store.save_project(p, uid)
    store.log_activity("analysis_completed", {"project": p.name, "analysis_id": analysis.id}, user_id=uid, project_id=p.id)
    return {"analysis": analysis, "project": p}
