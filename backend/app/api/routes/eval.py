"""Evaluation-results ingestion — metrics captured by executing the project's
own evaluation command locally via the ProjectIQ eval runner.

Honesty contract: these metrics carry verification_status
`experimentally_measured` only because a real command actually ran and its
output was captured. The evidence text always states WHERE it ran (the user's
own machine, not ProjectIQ's sandbox) and WHAT ran, so the value can be
re-verified by anyone re-running the same command.
"""
from __future__ import annotations

import math
import re

from fastapi import APIRouter, Depends, HTTPException

from ...core.auth import get_user_id, require_user
from ...models.schemas import Metric, VerificationStatus
from ...services.eval_parse import parse_stdout_metrics
from ...services.store import get_store

router = APIRouter(tags=["eval"])

# canonical key -> display label (order = display order)
_LABELS = [
    ("accuracy", "Accuracy"),
    ("test_accuracy", "Test accuracy"),
    ("precision", "Precision"),
    ("recall", "Recall"),
    ("f1", "F1-score"),
    ("roc_auc", "ROC-AUC"),
    ("auc", "ROC-AUC"),
    ("best_score", "Best CV score"),
    ("mean_test_score", "Mean CV score"),
]

_KEY_RE = re.compile(r"^[a-z0-9_]{1,40}$")
_EXECUTED_SUFFIX = " (executed)"


def _to_ratio(v: float) -> float | None:
    """Normalize to 0..1 (accepts bare percent scale 2..100)."""
    v = float(v)
    if 1 < v <= 100:
        v = v / 100.0
    if not math.isfinite(v) or v < 0 or v > 1.01:
        return None
    return round(v, 4)


@router.post("/projects/{project_id}/eval-results")
def record_eval_results(project_id: str, body: dict, user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    store = get_store()
    p = store.get_project(project_id, uid)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found.")

    analyses = store.list_analyses(project_id, uid)
    if not analyses:
        raise HTTPException(
            status_code=409,
            detail="Analyze the project first — eval results attach to its latest analysis.",
        )

    analysis = analyses[0]

    raw = body.get("metrics") if isinstance(body, dict) else None
    if not isinstance(raw, dict) or not raw:
        raise HTTPException(status_code=422, detail='No metrics provided. Expected {"metrics": {...}}.')
    if len(raw) > 30:
        raise HTTPException(status_code=422, detail="Too many metrics in one submission (max 30).")

    command = str(body.get("command") or "").strip()[:200]
    stdout_excerpt = str(body.get("stdout_excerpt") or "").strip()[:1500]

    # Prefer re-parsing the captured stdout server-side (proven we read the
    # actual output); fall back to runner-reported values when stdout parsing
    # yields nothing (e.g. metrics came from a results JSON file).
    parsed = parse_stdout_metrics(stdout_excerpt) if stdout_excerpt else {}
    if parsed:
        source_metrics, value_origin = parsed, "parsed from captured stdout"
    else:
        source_metrics, value_origin = {}, "reported by the runner after execution"
        for k, v in raw.items():
            if _KEY_RE.match(str(k)) and isinstance(v, (int, float)) and not isinstance(v, bool):
                nv = _to_ratio(float(v))
                if nv is not None:
                    source_metrics[str(k)] = nv
    if not source_metrics:
        raise HTTPException(
            status_code=422,
            detail=(
                "No recognized metrics found. Print lines like `accuracy: 0.91` "
                "(or write metrics.json) in your evaluation script and try again."
            ),
        )

    # Build executed metrics (dedup by label; only known keys, only valid ratios)
    created: list[Metric] = []
    seen_labels: set[str] = set()
    for key, label in _LABELS:
        if key not in source_metrics or label in seen_labels:
            continue
        seen_labels.add(label)
        created.append(
            Metric(
                analysis_id=analysis.id,
                project_id=project_id,
                name=f"{label}{_EXECUTED_SUFFIX}",
                value=source_metrics[key],
                unit="ratio",
                category="ml",
                methodology=(
                    f"Captured by the ProjectIQ eval runner: executed `{command or 'the project evaluation command'}` "
                    f"in the project's own local environment (the user's machine — not ProjectIQ's sandbox) and "
                    f"{value_origin}. Re-run the same command to verify this value."
                ),
                source="eval-runner (local execution)",
                verification_status=VerificationStatus.experimentally_measured,
                reproducibility=command or "the project evaluation command",
            )
        )
    if not created:
        raise HTTPException(status_code=422, detail="Metrics were found but none map to recognized ML metric names.")

    # Replace previous executed metrics on this analysis (re-runs overwrite),
    # keep everything else (static analysis, not_measured, committed results).
    existing = store.list_metrics(analysis.id, uid)
    kept = [m for m in existing if not m.name.endswith(_EXECUTED_SUFFIX)]
    store.replace_metrics(analysis.id, kept + created, uid)
    analysis.metrics = [m for m in (analysis.metrics or []) if not m.name.endswith(_EXECUTED_SUFFIX)] + created
    p.metrics_count = len(kept) + len(created)

    store.log_activity(
        "eval_results_recorded",
        {"project": p.name, "command": command or "(unspecified)", "metrics": [m.name for m in created]},
        user_id=uid,
        project_id=project_id,
    )
    return {"metrics": created, "command": command, "count": len(created)}
