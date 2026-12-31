"""Metrics + benchmark endpoints — owner-scoped."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ...core.auth import get_user_id, require_user
from ...models.schemas import BenchmarkRequest
from ...services.playbooks import build_priority, select_playbook
from ...services.store import get_store

router = APIRouter(tags=["metrics"])


@router.get("/analyses/{analysis_id}/metrics")
def get_metrics(analysis_id: str, user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    store = get_store()
    if not store.get_analysis(analysis_id, uid):
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return {"metrics": store.list_metrics(analysis_id, uid)}


@router.get("/analyses/{analysis_id}/priority")
def get_priority_metrics(analysis_id: str, user_id: str | None = Depends(get_user_id)):
    """The numbers that matter most for THIS project type, ranked + explained.

    Values come only from already-stored metrics — nothing is computed or
    fabricated here; unmatched priorities render as honest not_measured with
    guidance on how to make them measurable."""
    uid = require_user(user_id)
    store = get_store()
    analysis = store.get_analysis(analysis_id, uid)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    metrics = store.list_metrics(analysis_id, uid)

    if not getattr(analysis, "playbook_key", None):
        # legacy analysis: re-derive from retained source when available
        from ..services.analysis import get_retained_files
        files, _root = get_retained_files(analysis.project_id)
        if files:
            _readme = next((f.content for f in files
                            if f.path.lower().split("/")[-1].startswith("readme") and f.content), "")
            analysis.playbook_key = select_playbook(
                str(analysis.detected_category or ""), [f.path for f in files], _readme,
            )
    return build_priority(analysis, metrics)


@router.post("/projects/{project_id}/benchmarks")
def run_benchmark(project_id: str, body: BenchmarkRequest, user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    store = get_store()
    p = store.get_project(project_id, uid)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found.")
    # Benchmark execution (sandboxed service start + load testing) is not
    # available yet. ProjectIQ never fabricates performance numbers, so the
    # honest answer is a clear refusal rather than invented metrics.
    raise HTTPException(
        status_code=501,
        detail=(
            "Performance benchmarks aren't available in your workspace yet. "
            "Latency and throughput can only be reported after a controlled load-test run — "
            "we don't estimate or invent performance numbers."
        ),
    )
