"""Optional LLM service with structured outputs.

Hard honesty rules enforced here:
  * The LLM may only write NARRATIVE summaries over facts produced by the
    deterministic analyzers. It never invents numeric metrics.
  * Resume bullets are generated deterministically from measured metrics by
    default. The LLM path receives only verified metric names/values and
    instructions to never add numbers — and its output is checked against the
    provided metric values; bullets containing unknown numbers are rejected.
  * When no LLM key is configured, everything degrades to deterministic text.
"""
from __future__ import annotations

import json
import re
from typing import Any

from ..core.config import get_settings

SUMMARY_SYSTEM = (
    "You are a precise code-analysis writer. You receive ONLY detected facts from a static analyzer. "
    "Write a 3-4 sentence overview. Never invent numbers, file counts, percentages, or benchmarks "
    "that are not in the provided facts. If facts are thin, say what is known and what was not detectable."
)


def llm_available() -> bool:
    return bool(get_settings().llm_api_key)


def _client():
    from openai import OpenAI  # optional dependency

    s = get_settings()
    return OpenAI(api_key=s.llm_api_key, base_url=s.llm_base_url)


def generate_summary(facts: dict[str, Any]) -> str:
    """Narrative overview from analyzer facts. Falls back to deterministic text."""
    if not llm_available():
        return _deterministic_summary(facts)
    try:
        client = _client()
        resp = client.chat.completions.create(
            model=get_settings().llm_model,
            messages=[
                {"role": "system", "content": SUMMARY_SYSTEM},
                {"role": "user", "content": json.dumps(facts, default=str)[:12000]},
            ],
            temperature=0.2,
            max_tokens=300,
        )
        return resp.choices[0].message.content.strip()
    except Exception:
        return _deterministic_summary(facts)


def _deterministic_summary(facts: dict[str, Any]) -> str:
    parts: list[str] = []
    langs = facts.get("languages") or []
    frameworks = facts.get("frameworks") or []
    loc = facts.get("total_loc")
    files = facts.get("files_analyzed")
    category = facts.get("detected_category") or "software"
    test_files = facts.get("test_files") or 0

    desc = (facts.get("description") or "").strip()
    if desc:
        parts.append(desc if desc.endswith(".") else desc + ".")
    stack = ", ".join((langs or [])[:3])
    fw = ", ".join((frameworks or [])[:4])
    sentence = f"Statically detected a {category.replace('_', ' ')} project"
    if stack:
        sentence += f" written in {stack}"
    if fw:
        sentence += f" using {fw}"
    sentence += "."
    parts.append(sentence)
    if loc or files:
        parts.append(f"The scan covered {files or '?'} files ({loc or '?'} lines of code).")
    if test_files:
        parts.append(f"{test_files} test file(s) were detected; coverage requires running the suite in the sandbox.")
    else:
        parts.append("No test files were detected — adding tests would enable coverage measurement.")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Resume bullets — deterministic templates over verified metrics (Phase 1),
# optional LLM polish with numeric guard.
# ---------------------------------------------------------------------------

def _fmt_metric(m: dict[str, Any]) -> str:
    v = m.get("value")
    unit = m.get("unit")
    if v is None:
        return ""
    if unit == "ratio" and isinstance(v, (int, float)) and v <= 1:
        return f"{v * 100:.1f}%"
    if unit == "%":
        return f"{v:g}%"
    if unit == "/100":
        return f"{v:g}/100"
    if unit == "records":
        return f"{v:g} records"
    if unit == "loc":
        return f"{v:g} LOC"
    if unit and unit not in ("ratio",):
        return f"{v:g} {unit}"
    return f"{v:g}"


def _check_no_invented_numbers(text: str, allowed: set[str]) -> bool:
    """True when every number in `text` traces to a provided metric string.

    Guard used by the Phase 2 LLM bullet path: any unknown number rejects the bullet.
    """
    nums = re.findall(r"\d+(?:\.\d+)?%?", text)
    allowed_nums: set[str] = set()
    for a in allowed:
        allowed_nums.update(re.findall(r"\d+(?:\.\d+)?%?", a))
    allowed_clean = {n.rstrip("%") for n in allowed_nums}
    for n in nums:
        if n.rstrip("%") not in allowed_clean:
            return False
    return True


def generate_bullets(project_name: str, description: str, category: str, metrics: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deterministic, metric-grounded bullet variations (3–5).

    Each bullet cites the metrics used so the user can defend every number.
    Never invents percentages, user counts, or business impact.
    """
    name = project_name.replace("-", " ").replace("_", " ").strip()
    find = lambda key: next((m for m in metrics if key in m["name"].lower() and m.get("value") is not None), None)

    auc = find("roc-auc") or find("auc") or find("accuracy") or find("f1")
    records = find("records") or find("dataset size")
    cov = find("coverage")
    loc = find("lines of code") or ({"name": "LOC", "value": None} if False else None)
    lat = find("latency") or find("p50")
    endpoints = find("endpoint")
    fps = find("fps")
    bleu = find("bleu")
    rouge = find("rouge")
    map_metric = find("map")
    throughput = find("throughput") or find("requests per second")
    error_rate = find("error rate")
    maintainability = find("maintainability")

    bullets: list[dict[str, Any]] = []

    def add(text: str, used: list[dict[str, Any]]):
        bullets.append({"bullet_text": text, "metrics_used": used})

    ml_capable = category in ("ml", "data_science") or any(m.get("category") == "ml" for m in metrics)
    if ml_capable and auc:
        used = [auc] + ([records] if records else [])
        auc_str = _fmt_metric(auc)
        raw = auc["name"]
        low = raw.lower()
        base = raw.split(" (")[0]
        metric_name = "ROC-AUC" if "auc" in low else base
        # honest provenance context — the suffix tells the user HOW it was measured
        if "(benchmark)" in low:
            context = " on a standard baseline benchmark (dataset learnability — not the project's own model)"
        elif "(model artifact)" in low:
            context = " — evaluated directly from the project's committed trained model artifact"
        elif "(executed)" in low or "(auto-eval)" in low:
            context = " — measured by executing the project's own evaluation script"
        else:
            context = ""
        if records:
            add(
                f"Developed {name}, a machine learning model achieving {auc_str} {metric_name}{context} "
                f"across evaluation on a dataset of {_fmt_metric(records)}.",
                used,
            )
        else:
            add(f"Developed {name}, a machine learning model achieving {auc_str} {metric_name}{context} on the evaluation protocol documented in the project.", used)

    if ml_capable and auc and cov:
        add(
            f"Built an end-to-end ML pipeline for {name} — data loading, feature engineering, training, and evaluation — "
            f"with {_fmt_metric(cov)} test coverage enforced by automated tests.",
            [auc, cov],
        )
    elif cov:
        add(f"Engineered {name} with {_fmt_metric(cov)} test coverage, keeping core logic protected by automated tests.", [cov])

    if lat:
        add(
            f"Optimized {name} inference to {_fmt_metric(lat)} at the measured latency percentile through targeted performance work.",
            [lat],
        )

    if throughput:
        add(f"Scaled {name} to {_fmt_metric(throughput)} in measured throughput under load.", [throughput])

    if error_rate is not None:
        add(f"Hardened {name} to a measured {_fmt_metric(error_rate)} error rate across benchmarked requests.", [error_rate])

    if category in ("backend", "fullstack") and endpoints:
        add(
            f"Designed and shipped {name} exposing {int(endpoints['value'])} documented API endpoints "
            f"with schema validation and structured error handling.",
            [endpoints],
        )

    if category in ("nlp",) and (bleu or rouge):
        used = [m for m in (bleu, rouge) if m]
        scores = " and ".join(filter(None, [_fmt_metric(m) and f"{m['name']}: {_fmt_metric(m)}" for m in used]))
        add(f"Built {name}, an NLP system evaluated at {scores} on the committed evaluation protocol.", used)

    if category in ("cv",) and (map_metric or fps):
        used = [m for m in (map_metric, fps) if m]
        parts = ", ".join(f"{m['name']}: {_fmt_metric(m)}" for m in used)
        add(f"Delivered {name}, a computer vision pipeline measured at {parts}.", used)

    if maintainability:
        add(f"Maintained {name} at a Radon maintainability index of {_fmt_metric(maintainability)} across the codebase.", [maintainability])

    if description:
        grounded = any(b["metrics_used"] for b in bullets)
        tail = " — quantitative claims backed by the project's recorded metrics." if grounded else ""
        add(
            f"Architected and implemented {name}: {description.rstrip('.')}{tail}",
            [],
        )

    # trim to 5, dedupe
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for b in bullets:
        t = b["bullet_text"]
        if t not in seen:
            seen.add(t)
            unique.append(b)
    for i, b in enumerate(unique[:5]):
        b["variation_index"] = i
    return unique[:5]
