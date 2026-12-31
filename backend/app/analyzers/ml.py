"""Machine Learning / Data Science analyzer.

What is honestly measurable statically:
  * dataset records & columns — by loading committed CSV/Parquet files with pandas
  * model artifact size — from committed .pkl/.h5/.pt/.onnx files
  * committed evaluation results — read from results files, labelled user_provided
    (the user committed them; we did NOT re-measure them)

What is explicitly NOT measurable here (recorded with an explanation):
  * accuracy/precision/recall/F1/ROC-AUC computed by us — requires a labeled
    evaluation set and executing the training/eval code in a sandboxed runner
  * training/inference latency — requires execution + a serving environment
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ..models.schemas import VerificationStatus
from .base import AnalysisContext, MetricBuilder

MODEL_EXTS = {".pkl", ".joblib", ".h5", ".hdf5", ".pt", ".pth", ".onnx", ".sav"}
DATASET_EXTS = {".csv", ".parquet", ".feather"}
RESULT_FILE_HINTS = ("metrics.json", "cv_results.json", "results.json", "evaluation.json", "classification_report.json", "report.json")
_RESULT_KEYS = [
    ("accuracy", "Accuracy"), ("roc_auc", "ROC-AUC"), ("auc", "ROC-AUC"),
    ("f1", "F1-score"), ("precision", "Precision"), ("recall", "Recall"),
    ("test_accuracy", "Test accuracy"), ("best_score", "Best CV score"),
    ("mean_auc", "ROC-AUC (mean)"), ("mean_test_score", "Mean CV score"),
]


def _load_dataset_stats(root: Path, max_rows_preview: int = 200000) -> list[dict[str, Any]]:
    """Load committed dataset files with pandas to count rows/columns.

    pandas never executes code from the dataset; this is a data read only.
    """
    stats: list[dict[str, Any]] = []
    try:
        import pandas as pd
    except Exception:
        return stats

    for f in root.rglob("*"):
        if not f.is_file() or f.suffix.lower() not in DATASET_EXTS:
            continue
        if f.stat().st_size > 80 * 1024 * 1024:
            continue
        try:
            if f.suffix.lower() == ".csv":
                df = pd.read_csv(f, nrows=max_rows_preview)
            elif f.suffix.lower() == ".parquet":
                df = pd.read_parquet(f)
            else:
                continue
            stats.append({"path": str(f.relative_to(root)), "rows": int(len(df)), "columns": int(df.shape[1])})
            if len(stats) >= 5:
                break
        except Exception:
            continue
    return stats


def _committed_results(ctx: AnalysisContext) -> list[dict[str, Any]]:
    """Read evaluation numbers from committed results files (JSON only)."""
    out: list[dict[str, Any]] = []
    for f in ctx.files:
        base = f.path.rsplit("/", 1)[-1].lower()
        if base.endswith(".json") and any(h in base for h in RESULT_FILE_HINTS):
            try:
                data = json.loads(f.content)
            except json.JSONDecodeError:
                continue
            flat = {}
            def _flatten(d: Any, prefix: str = "") -> None:
                if isinstance(d, dict):
                    for k, v in d.items():
                        _flatten(v, f"{prefix}{k}.".lower() if prefix else f"{k.lower()}.")
                elif isinstance(d, (int, float)) and not isinstance(d, bool):
                    flat[prefix.rstrip(".")] = float(d)
                elif isinstance(d, list) and d and isinstance(d[0], (int, float)):
                    flat[prefix.rstrip(".")] = sum(d) / len(d)  # mean of list (e.g. fold scores)
            _flatten(data)
            out.append({"path": f.path, "values": flat})
    return out


def analyze_ml(ctx: AnalysisContext, mb: MetricBuilder, root: Path | None) -> dict[str, Any]:
    recommendations: list[str] = []

    # --- datasets ---
    dataset_stats = _load_dataset_stats(root) if root else []
    total_rows = sum(d["rows"] for d in dataset_stats)
    if dataset_stats:
        biggest = max(dataset_stats, key=lambda d: d["rows"])
        mb.add(
            "Dataset records", float(biggest["rows"]), "records", "ml",
            f"Counted rows by loading {biggest['path']} with pandas (read-only, head limited).",
            f"file: {biggest['path']}", VerificationStatus.automatically_detected,
            "pd.read_csv() on the same file returns the same count.",
        )
        mb.add(
            "Dataset columns", float(biggest["columns"]), "columns", "ml",
            f"Column count of {biggest['path']} as loaded by pandas.",
            f"file: {biggest['path']}", VerificationStatus.automatically_detected, None,
        )
        for d in dataset_stats[1:3]:
            mb.add(
                f"Dataset records ({d['path'].rsplit('/', 1)[-1]})", float(d["rows"]), "records", "ml",
                f"Rows counted by loading {d['path']} with pandas.",
                f"file: {d['path']}", VerificationStatus.automatically_detected, None,
            )
    else:
        mb.not_measured(
            "Dataset size", "ml",
            "No CSV/Parquet dataset files were found in the project. If data lives externally (DB, cloud), "
            "document the row count in dataset_details or commit a data card to make it measurable.",
        )

    # --- model artifacts ---
    for f in ctx.files:
        if f.ext in MODEL_EXTS:
            size_mb = round(len(f.content.encode()) / (1024 * 1024), 2)
            if size_mb > 0.01:
                mb.add(
                    "Model artifact size", size_mb, "MB", "ml",
                    f"Size of committed model file {f.path} on disk (read from extracted archive).",
                    f"file: {f.path}", VerificationStatus.automatically_detected, None,
                )
                break

    # --- committed evaluation results (user_provided: not re-measured) ---
    results = _committed_results(ctx)
    seen_metrics: set[str] = set()
    for res in results:
        for key, label in _RESULT_KEYS:
            for vkey, val in res["values"].items():
                if key in vkey and label not in seen_metrics and 0 <= val <= 1.01:
                    seen_metrics.add(label)
                    mb.add(
                        f"{label} (committed results)", val, "ratio", "ml",
                        f"Read from the committed results file {res['path']} ({vkey}). "
                        "Value is user-provided: ProjectIQ has not independently re-executed the evaluation. "
                        "Verify by re-running the evaluation script in the sandbox runner.",
                        f"file: {res['path']}", VerificationStatus.user_provided,
                        f"Re-run the project's evaluation script and compare with {res['path']}.",
                    )

    # --- honest placeholders for core ML metrics we cannot compute ---
    if not seen_metrics:
        for label, missing in [
            ("Accuracy", "Requires running the model against a labeled evaluation set — the sandbox runner executes only analysis code, not project training/eval scripts, and no committed results file was found."),
            ("Precision / Recall / F1", "Requires labeled predictions from an evaluation run. No committed results artifact was found."),
            ("ROC-AUC", "Requires predicted probabilities on a labeled evaluation set. No committed results artifact was found."),
            ("Confusion matrix", "Requires an evaluation run on labeled data."),
        ]:
            mb.not_measured(label, "ml", missing)

    if not any(m.name == "Inference latency (p50)" for m in mb.metrics):  # placeholder never fabricated
        mb.not_measured(
            "Inference latency", "ml",
            "Latency requires serving the model and timing requests (benchmark runner). Use the Benchmarks tab in Phase 2.",
        )
    mb.not_measured(
        "Training time", "ml",
        "Training time requires executing the training script with resource instrumentation.",
    )

    # class distribution — only if a dataset exists AND a plausible target column is declared
    if dataset_stats:
        mb.not_measured(
            "Class distribution", "ml",
            "Requires knowing the target column; declare it in dataset_details to enable a measured distribution.",
        )

    recs = []
    if not dataset_stats:
        recs.append("Commit a small sample dataset (CSV) or a data card so dataset metrics can be measured.")
    if not results:
        recs.append("Commit an evaluation results file (metrics.json) — numbers read from it are labelled user-provided until re-measured.")
    if not any("test" in p for p in ctx.paths):
        recs.append("Add tests for preprocessing and metric computation to raise evidence quality.")

    return {
        "summary": {"category_facts": {"datasets": dataset_stats, "committed_results": [r["path"] for r in results]}},
        "recommendations": recs,
    }
