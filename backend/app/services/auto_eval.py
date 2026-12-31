"""Auto-eval: the "repo do, numbers lo" engine.

After static analysis, look for the project's own evaluation script
(evaluate.py / eval.py / …) in the extracted repo and RUN it in a bounded
subprocess on the machine running ProjectIQ. Whatever recognized metrics it
prints (`accuracy: 0.91`) become experimentally_measured metrics with full
provenance: which script ran, under which timeout, parsed from which output.
Nothing printed → nothing recorded — values are never fabricated.

Safety rails:
- off by default in production (AUTO_EVAL_ENABLED=true to force on)
- subprocess timeout (AUTO_EVAL_TIMEOUT_SECONDS, default 60, hard cap 600)
- only small .py scripts from a fixed candidate list; never shell, never .ipynb
- minimal environment (no ProjectIQ secrets are passed through)
- output capped before parsing; a runaway script dies at the timeout
"""
from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from ..models.schemas import Metric, VerificationStatus
from ..core.config import get_settings
from .eval_parse import parse_stdout_metrics, unit_for
from .store import get_store

logger = logging.getLogger("projectiq")

EVAL_SCRIPT_CANDIDATES = (
    "evaluate.py",
    "eval.py",
    "evaluation.py",
    "scripts/evaluate.py",
    "scripts/eval.py",
    "evaluation/evaluate.py",
)
_SUFFIX = " (auto-eval)"
_MAX_OUTPUT_CHARS = 200_000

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
    # biometric / security metrics
    ("far", "FAR"),
    ("frr", "FRR"),
    ("eer", "EER"),
    ("liveness", "Liveness catch rate"),
    # performance metrics (typed units)
    ("latency", "Latency"),
    ("latency_ms", "Latency"),
    ("p95_latency", "P95 latency"),
    ("fps", "FPS"),
    ("throughput", "Throughput"),
    ("error_rate", "Error rate"),
    ("map", "mAP"),
    ("r2", "R2 score"),
]


def find_eval_script(root: Path) -> Path | None:
    for rel in EVAL_SCRIPT_CANDIDATES:
        p = root / rel
        if p.is_file() and p.suffix == ".py" and p.stat().st_size < 256 * 1024:
            return p
    return None


def _minimal_env() -> dict[str, str]:
    # Keep PATH and HOME from the parent process: user evaluation scripts
    # legitimately need $HOME (their own config/secrets) and PATH (brew tools
    # like afconvert/ffmpeg). ProjectIQ secrets are still not passed through.
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": os.environ.get("HOME", "/tmp"),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "TERM": "dumb",
    }
    # macOS: some numpy/scipy builds need this to locate their libs
    for k in ("DYLD_LIBRARY_PATH", "DYLD_FALLBACK_LIBRARY_PATH"):
        if os.environ.get(k):
            env[k] = os.environ[k]
    return env


def run_eval_script(script: Path) -> dict[str, Any]:
    """Execute the script; return {status, parsed, log_excerpt, returncode}."""
    s = get_settings()
    cmd = [sys.executable, str(script)]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(script.parent),
            capture_output=True,
            text=True,
            timeout=s.auto_eval_timeout,
            env=_minimal_env(),
        )
    except subprocess.TimeoutExpired as e:
        out = ((e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or ""))
        err = ((e.stderr or b"").decode(errors="replace") if isinstance(e.stderr, bytes) else (e.stderr or ""))
        return {
            "status": "timeout",
            "parsed": {},
            "log_excerpt": (out + err)[-2000:],
            "returncode": None,
        }
    except Exception as e:  # noqa: BLE001
        return {"status": "failed", "parsed": {}, "log_excerpt": str(e)[-2000:], "returncode": None}

    combined = ((proc.stdout or "") + "\n" + (proc.stderr or ""))[-_MAX_OUTPUT_CHARS:]
    return {
        "status": "ran",
        "parsed": parse_stdout_metrics(combined),
        "log_excerpt": combined[-2000:],
        "returncode": proc.returncode,
    }


def maybe_auto_eval(project, analysis, user_id: str, root: Path | None) -> dict[str, Any]:
    """Entry point called after a completed analysis with a known root dir.

    Mutates `analysis` (metrics + recommendations) and persists the extra
    metrics via the store. Returns a small status dict for logs.
    """
    s = get_settings()
    result: dict[str, Any] = {"status": "disabled", "script": None, "metrics": []}

    if root is None:
        logger.info("auto-eval skipped: no extracted root for this analysis")
        return result
    if not s.auto_eval_active:
        # Honest skip: the script exists but evaluation is disabled — say so
        # in recommendations instead of vanishing silently.
        script = find_eval_script(root)
        if script is not None:
            analysis.recommendations.append(
                f"Auto-eval: {script.relative_to(root)} was found but evaluation is disabled "
                f"(ENVIRONMENT is production). Set AUTO_EVAL_ENABLED=true to measure it."
            )
            get_store().save_analysis(analysis, user_id)
        logger.info("auto-eval skipped: disabled (ENVIRONMENT=%s)", s.environment)
        return result
    script = find_eval_script(root)
    if script is None:
        logger.info("auto-eval skipped: no evaluate.py-style script found in %s", root)
        return result

    result["script"] = str(script.relative_to(root))
    run = run_eval_script(script)

    rel = result["script"]
    if run["status"] == "timeout":
        analysis.recommendations.append(
            f"Auto-eval: {rel} was stopped after {s.auto_eval_timeout}s — keep the evaluation script fast "
            f"(load pre-trained artifacts, evaluate on a small test split) and re-analyze."
        )
        store = get_store()
        store.save_analysis(analysis, user_id)
        logger.info("auto-eval: %s timed out after %ss", rel, s.auto_eval_timeout)
        result["status"] = "timeout"
        return result

    parsed = run["parsed"]
    if run["status"] != "ran":
        analysis.recommendations.append(
            f"Auto-eval: {rel} could not be executed ({run['log_excerpt'][-200:]})."
        )
        store = get_store()
        store.save_analysis(analysis, user_id)
        logger.info("auto-eval: %s failed: %s", rel, run["log_excerpt"][-300:])
        result["status"] = "failed"
        return result

    if not parsed:
        analysis.recommendations.append(
            f"Auto-eval: ran {rel} but it printed no recognized metrics. Make it print lines like "
            f"`accuracy: 0.91` (or write a metrics.json) and re-analyze to get measured numbers."
        )
        store = get_store()
        store.save_analysis(analysis, user_id)
        logger.info("auto-eval: %s ran but printed no recognized metrics", rel)
        result["status"] = "no_metrics"
        return result

    created: list[Metric] = []
    seen: set[str] = set()
    for key, label in _LABELS:
        if key in parsed and label not in seen:
            seen.add(label)
            created.append(
                Metric(
                    analysis_id=analysis.id,
                    project_id=project.id,
                    name=f"{label}{_SUFFIX}",
                    value=parsed[key],
                    unit=unit_for(key),
                    category="ml",
                    methodology=(
                        f"Executed automatically during analysis: `python {rel}` ran in the project's own "
                        f"environment on the machine running ProjectIQ (subprocess, {s.auto_eval_timeout}s cap) "
                        f"and the value was parsed from its printed output. Re-run `python {rel}` in the "
                        f"project to verify this value."
                    ),
                    source="auto-eval (in-analysis execution)",
                    verification_status=VerificationStatus.experimentally_measured,
                    reproducibility=f"python {rel}",
                )
            )

    store = get_store()
    existing = store.list_metrics(analysis.id, user_id)
    kept = [m for m in existing if not m.name.endswith(_SUFFIX)]
    store.replace_metrics(analysis.id, kept + created, user_id)
    analysis.metrics = [m for m in (analysis.metrics or []) if not m.name.endswith(_SUFFIX)] + created
    project.metrics_count = len(kept) + len(created)
    store.save_analysis(analysis, user_id)

    store.log_activity(
        "auto_eval_completed",
        {"project": project.name, "script": rel, "metrics": [m.name for m in created]},
        user_id=user_id,
        project_id=project.id,
    )
    result["status"] = "measured"
    result["metrics"] = [m.name for m in created]
    return result
