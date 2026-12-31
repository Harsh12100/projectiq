"""Analysis pipeline orchestrator.

Detection → code quality → category-specific analyzer → summary + report.
Runs entirely on static reads; nothing is executed; nothing invented.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ..analyzers import backend_api, code_quality, detection, ml, web
from ..analyzers.backend_api import extract_endpoints
from ..analyzers import universal
from ..analyzers.base import AnalysisContext, FileNode, MetricBuilder
from ..core.security import scan_for_secrets
from ..models.schemas import (
    AnalysisStatus, AnalysisSummary, Project, ProjectCategory, new_id, now_iso,
)
from . import llm, playbooks

# in-memory source retention for re-runs (project_id -> (files, root))
_FILES: dict[str, tuple[list[FileNode], Path | None]] = {}


def retain_files(project_id: str, files: list[FileNode], root: Path | None) -> None:
    _FILES[project_id] = (files, root)


def get_retained_files(project_id: str) -> tuple[list[FileNode] | None, Path | None]:
    files, root = _FILES.get(project_id, (None, None))
    return files, root


def has_retained_files(project_id: str) -> bool:
    return project_id in _FILES


def _generic_analyzer(ctx: AnalysisContext, mb: MetricBuilder) -> dict[str, Any]:
    """Phase 2 categories: still record honest placeholders, no fake metrics."""
    cat = ctx.detected.get("detected_category", "other")
    category_labels = {
        "genai": "GenAI/RAG retrieval metrics", "dl": "training/inference metrics",
        "nlp": "BLEU/ROUGE scores", "cv": "mAP/FPS metrics",
        "data_engineering": "pipeline throughput metrics", "mobile": "mobile performance metrics",
    }
    label = category_labels.get(cat, "category-specific metrics")
    mb.not_measured(
        label, cat,
        f"Category-specific analyzers for '{cat}' land in Phase 2. Static detection facts below are real; "
        "no category metrics are fabricated before the analyzer exists.",
    )
    return {"summary": {}, "recommendations": ["Deeper category-specific analysis for this project type ships in Phase 2."]}


def run_pipeline(project: Project, files: list[FileNode], root: Path | None, forced_category: str | None = None) -> AnalysisSummary:
    analysis_id = new_id("an")
    started = now_iso()

    ctx = AnalysisContext(project=project, files=files)
    detection.run_detection(ctx)
    mb = MetricBuilder(analysis_id, project.id)

    detected_cat = forced_category if forced_category and forced_category != "auto" else ctx.detected.get("detected_category", "other")
    ctx.detected["detected_category"] = detected_cat
    try:
        category = ProjectCategory(detected_cat)
    except ValueError:
        category = ProjectCategory.other

    # project-type playbook: which numbers matter most for THIS project
    _readme = next((f.content for f in ctx.files
                    if f.path.lower().split("/")[-1].startswith("readme") and f.content), "")
    playbook_key = playbooks.select_playbook(detected_cat, [f.path for f in ctx.files], _readme)
    ctx.detected["playbook_key"] = playbook_key

    # category analyzer dispatch (Phase 1: ml/data_science, backend, fullstack/frontend)
    if category in (ProjectCategory.ml, ProjectCategory.data_science):
        cat_result = ml.analyze_ml(ctx, mb, root)
    elif category == ProjectCategory.backend:
        cat_result = backend_api.analyze_backend(ctx, mb)
    elif category in (ProjectCategory.fullstack, ProjectCategory.frontend):
        cat_result = web.analyze_web(ctx, mb)
    else:
        cat_result = _generic_analyzer(ctx, mb)

    # universal metrics — measured for EVERY project, every category
    universal.run_universal_metrics(ctx, mb)

    qual = code_quality.run_quality(ctx, mb, analysis_id)
    # endpoint extraction runs for every category (a repo can be ML + serve an API)
    endpoints = extract_endpoints(ctx)

    # secrets scan (security requirement) — reports categories only, never values
    secrets: list[str] = []
    for f in files:
        secrets.extend(scan_for_secrets(f.content))
    secrets = sorted(set(secrets))

    recommendations = qual["recommendations"] + cat_result.get("recommendations", [])
    if secrets:
        recommendations.insert(0, "Potential hardcoded secrets detected (" + ", ".join(secrets) + "). Rotate credentials and move them to environment variables.")

    # narrative summary
    facts = {
        "detected_category": detected_cat,
        "languages": ctx.detected.get("languages", []),
        "frameworks": ctx.detected.get("frameworks", []),
        "databases": ctx.detected.get("databases", []),
        "total_loc": qual["quality"].get("total_loc"),
        "files_analyzed": qual["quality"].get("files_analyzed"),
        "test_files": qual["quality"].get("test_files"),
        "description": project.description or "",
        "complexity_avg": qual["quality"].get("complexity_avg"),
        "maintainability_index": qual["quality"].get("maintainability_index"),
    }
    overview = llm.generate_summary(facts)

    fw = facts["frameworks"]
    arch_parts = []
    if ctx.detected.get("entry_points"):
        arch_parts.append("Entry points: " + ", ".join(ctx.detected["entry_points"][:4]))
    if fw:
        arch_parts.append("Framework layer(s): " + ", ".join(fw[:6]))
    if facts["databases"]:
        arch_parts.append("Datastores referenced: " + ", ".join(facts["databases"]))
    arch_text = ". ".join(arch_parts) + "." if arch_parts else "Structure inference not available for this codebase yet."

    cq_narrative = (
        f"{facts['files_analyzed']} files scanned ({facts['total_loc']:,} LOC) across "
        f"{', '.join(facts['languages'][:3]) or 'the codebase'}. "
        + (f"Average complexity {qual['quality']['complexity_avg']} with maintainability index {qual['quality']['maintainability_index']}. "
           if qual['quality'].get('complexity_avg') is not None else
           "Python-specific complexity/maintainability numbers require Python sources; only structural facts are reported. ")
        + (f"{qual['quality']['test_files']} test file(s) detected." if qual['quality'].get('test_files') else "No test files detected.")
    )

    summary = AnalysisSummary(
        id=analysis_id,
        project_id=project.id,
        status=AnalysisStatus.completed,
        detected_category=category,
        playbook_key=playbook_key,
        summary={
            "headline": f"{category.value.replace('_', ' ').title()} project — {facts['files_analyzed']} files, {facts['total_loc']:,} LOC",
            "overview": overview,
            "architecture": arch_text,
            "code_quality": cq_narrative,
        },
        code_quality=qual["quality"],
        architecture={
            "structure": sorted({p.rsplit("/", 1)[0] for p in ctx.paths if "/" in p})[:20],
            "entry_points": ctx.detected.get("entry_points", []),
            "api_endpoints": cat_result.get("summary", {}).get("api_endpoints") or [e.model_dump() for e in endpoints],
            "databases": facts["databases"],
        },
        recommendations=recommendations[:8],
        metrics=[],
        started_at=started,
        completed_at=now_iso(),
        error_message=None,
    )
    # security findings live in the summary narrative, never as fabricated metrics
    if secrets:
        summary.summary["security"] = {"secrets_found": secrets}
    # attach metrics (collected by the builder during analysis)
    summary.metrics = mb.metrics
    return summary
