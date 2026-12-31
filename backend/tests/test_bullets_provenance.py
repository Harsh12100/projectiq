"""Bullets must use measured metrics regardless of detected category, with
honest provenance wording (benchmark ≠ own model; artifact/executed = own).
"""
from app.services.llm import generate_bullets


def _m(name, value=0.98, category="ml"):
    return {"name": name, "value": value, "unit": "ratio", "category": category, "verification_status": "experimentally_measured"}


def test_benchmark_metric_used_even_when_category_is_other():
    out = generate_bullets("data csv", "ZIP upload · 2 files extracted", "other", [_m("Accuracy (benchmark)")])
    assert out, "benchmark metric alone must yield a bullet"
    b = out[0]
    assert any(m["name"] == "Accuracy (benchmark)" for m in b["metrics_used"])
    assert "98.0%" in b["bullet_text"]
    assert "baseline benchmark" in b["bullet_text"]
    assert "not the project's own model" in b["bullet_text"]


def test_artifact_metric_says_evaluated_from_artifact():
    out = generate_bullets("vision", "", "ml", [_m("Accuracy (model artifact)", 0.91)])
    assert "evaluated directly from the project's committed trained model artifact" in out[0]["bullet_text"]
    assert "91.0%" in out[0]["bullet_text"]


def test_executed_metric_says_measured_by_execution():
    out = generate_bullets("upasthiti", "", "ml", [_m("Accuracy (executed)", 0.87)])
    assert "measured by executing the project's own evaluation script" in out[0]["bullet_text"]
    assert "87.0%" in out[0]["bullet_text"]


def test_generic_bullet_no_false_grounding_claim():
    out = generate_bullets("widget", "ZIP upload · 2 files extracted", "other", [])
    assert out
    assert "quantitative claims backed" not in out[0]["bullet_text"]


def test_grounding_clause_only_when_metrics_attached():
    out = generate_bullets("widget", "ZIP upload · 2 files extracted", "ml", [_m("Accuracy (benchmark)")])
    texts = [b["bullet_text"] for b in out]
    generic = [t for t in texts if t.startswith("Architected")]
    assert generic and "quantitative claims backed" in generic[0]
