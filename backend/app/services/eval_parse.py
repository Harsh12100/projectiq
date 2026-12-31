"""Parse evaluation metrics from a project's own evaluation output.

Accepts stdout text (and parsed JSON results objects) and extracts values for
known metric keys only. Values are normalized to a 0..1 ratio scale when they
arrive on a percent scale. Nothing is invented: keys that never appear are
absent from the result — never fabricated.
"""
from __future__ import annotations

import math
import re
from typing import Any

# canonical key map: every alias we accept -> canonical key
_KEYS = {
    "test_accuracy": "test_accuracy",
    "accuracy": "accuracy",
    "roc_auc": "roc_auc",
    "roc-auc": "roc_auc",
    "auc": "auc",
    "f1_score": "f1",
    "f1-score": "f1",
    "f1": "f1",
    "precision": "precision",
    "recall": "recall",
    "best_score": "best_score",
    "mean_test_score": "mean_test_score",
    # biometric / security metrics
    "far": "far",
    "false_accept_rate": "far",
    "false_acceptance_rate": "far",
    "frr": "frr",
    "false_reject_rate": "frr",
    "false_rejection_rate": "frr",
    "eer": "eer",
    "equal_error_rate": "eer",
    "liveness": "liveness",
    "spoof_detection_rate": "liveness",
    # performance metrics (typed units, not ratios)
    "latency": "latency",
    "latency_ms": "latency_ms",
    "p95_latency": "p95_latency",
    "p95": "p95_latency",
    "fps": "fps",
    "frames_per_second": "fps",
    "throughput": "throughput",
    "rps": "throughput",
    "requests_per_second": "throughput",
    "error_rate": "error_rate",
    "map": "map",
    "r2": "r2",
    "r2_score": "r2",
}

# canonical key -> unit. Everything not listed here is a 0..1 ratio.
UNIT_BY_KEY = {
    "latency": "s", "latency_ms": "ms", "p95_latency": "s",
    "fps": "fps", "throughput": "rps",
}


def unit_for(key: str) -> str:
    return UNIT_BY_KEY.get(key, "ratio")


# "Accuracy: 0.91" / "Test accuracy = 91%" / "F1-score: 0.83"
_LINE_RE = re.compile(
    r"(?P<key>[A-Za-z_][A-Za-z0-9_\- ]*?)\s*[:=]\s*(?P<val>-?\d+(?:\.\d+)?)\s*(?P<pct>%)?"
)


def _canon(key: str) -> str | None:
    k = key.strip().lower().replace(" ", "_")
    return _KEYS.get(k)


def _norm(key: str, val: float, pct_suffix: bool) -> float | None:
    v = float(val)
    if key in ("latency", "p95_latency"):
        return round(v, 4) if 0 <= v <= 3600 else None  # seconds, never % scaled
    if key == "latency_ms":
        return round(v, 3) if 0 <= v <= 3_600_000 else None
    if key in ("fps", "throughput"):
        return round(v, 2) if 0 <= v <= 1_000_000 else None
    # ratio family
    if pct_suffix and 0 < v <= 100:
        v = v / 100.0
    elif not pct_suffix and 1 < v <= 100:
        # bare percent scale, e.g. "accuracy: 91"
        v = v / 100.0
    if not math.isfinite(v) or v < 0 or v > 1.01:
        return None
    return round(v, 4)


def parse_stdout_metrics(text: str) -> dict[str, float]:
    """Extract known metrics from evaluation stdout like 'accuracy: 0.91'."""
    out: dict[str, float] = {}
    for line in (text or "").splitlines():
        m = _LINE_RE.search(line)
        if not m:
            continue
        key = _canon(m.group("key"))
        if not key:
            continue
        try:
            val = float(m.group("val"))
        except ValueError:
            continue
        v = _norm(key, val, bool(m.group("pct")))
        if v is not None:
            out[key] = v
    return out


def parse_json_metrics(payload: Any) -> dict[str, float]:
    """Extract known metrics from a parsed JSON results object (any nesting)."""
    out: dict[str, float] = {}
    flat: dict[str, float] = {}

    def _walk(d: Any, prefix: str = "") -> None:
        if isinstance(d, dict):
            for k, v in d.items():
                _walk(v, f"{prefix}{k}.")
        elif isinstance(d, (int, float)) and not isinstance(d, bool):
            flat[prefix.rstrip(".")] = float(d)

    _walk(payload)
    for full_key, val in flat.items():
        leaf = full_key.rsplit(".", 1)[-1]
        key = _canon(leaf)
        if key is None:
            continue
        v = _norm(key, val, False)
        if v is not None:
            out.setdefault(key, v)
    return out
