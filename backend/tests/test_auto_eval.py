"""Auto-eval ("repo do, numbers lo"): a repo with an evaluate.py gets its
printed metrics recorded as experimentally_measured during analysis itself —
no user-side steps. Honesty rails: junk output → no values + actionable
recommendation; runaway script → timeout; no script → nothing happens.
"""
import io
import zipfile

import pytest
from fastapi.testclient import TestClient

client = TestClient(app := __import__("app.main", fromlist=["app"]).app)


def _zip_bytes(entries: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
    return buf.getvalue()


def _analyze(entries: dict[str, str], name: str = "auto eval project") -> dict:
    r = client.post(
        "/api/v1/analyze",
        files={"file": ("project.zip", _zip_bytes(entries), "application/zip")},
        data={"name": name},
    )
    assert r.status_code == 200, r.text
    return r.json()


def _auto_metrics(analysis: dict) -> list[dict]:
    return [m for m in analysis["metrics"] if m["name"].endswith("(auto-eval)")]


def test_auto_eval_records_measured_metrics():
    body = _analyze({
        "requirements.txt": "scikit-learn\n",
        "src/model.py": "from sklearn.ensemble import RandomForestClassifier\n",
        "evaluate.py": (
            "print('loading test split...')\n"
            "print('accuracy: 0.87')\n"
            "print('f1: 0.72')\n"
        ),
    })
    auto = _auto_metrics(body["analysis"])
    by_name = {m["name"]: m for m in auto}
    assert by_name["Accuracy (auto-eval)"]["value"] == 0.87
    assert by_name["F1-score (auto-eval)"]["value"] == 0.72
    assert by_name["Accuracy (auto-eval)"]["verification_status"] == "experimentally_measured"
    assert "evaluate.py" in by_name["Accuracy (auto-eval)"]["methodology"]
    assert by_name["Accuracy (auto-eval)"]["reproducibility"] == "python evaluate.py"


def test_disabled_auto_eval_with_script_is_honest(monkeypatch):
    """Script exists + evaluation disabled -> recommendation, never silence."""
    import tempfile
    from pathlib import Path as _P
    from app.services import auto_eval as mod
    from app.models.schemas import AnalysisSummary, Project, ProjectCategory

    class _OffSettings:
        auto_eval_active = False
        auto_eval_timeout = 60
        environment = "production"

    monkeypatch.setattr(mod, "get_settings", lambda: _OffSettings())
    root = _P(tempfile.mkdtemp())
    (root / "evaluate.py").write_text("print('accuracy: 0.9')\n")

    p = Project(name="honest skip", category=ProjectCategory.ml)
    a = AnalysisSummary(project_id=p.id, status="completed", detected_category=ProjectCategory.ml)
    r = mod.maybe_auto_eval(p, a, "u", root)
    assert r["status"] == "disabled"
    assert any("AUTO_EVAL_ENABLED" in x for x in a.recommendations)


def test_auto_eval_biometric_security_metrics():
    """far/frr/eer/liveness/latency printed by evaluate.py become measured metrics."""
    body = _analyze({
        "requirements.txt": "scikit-learn\n",
        "src/model.py": "from sklearn.ensemble import RandomForestClassifier\n",
        "evaluate.py": (
            "print('accuracy: 0.93')\n"
            "print('far: 2%')\n"
            "print('frr: 0.05')\n"
            "print('eer: 0.03')\n"
            "print('liveness: 0.9')\n"
            "print('latency: 0.42')\n"
        ),
    })
    by_name = {m["name"]: m for m in _auto_metrics(body["analysis"])}
    assert by_name["FAR (auto-eval)"]["value"] == 0.02          # percent -> ratio
    assert by_name["FAR (auto-eval)"]["unit"] == "ratio"
    assert by_name["FRR (auto-eval)"]["value"] == 0.05
    assert by_name["EER (auto-eval)"]["value"] == 0.03
    assert by_name["Liveness catch rate (auto-eval)"]["value"] == 0.9
    lat = by_name["Latency (auto-eval)"]
    assert lat["value"] == 0.42 and lat["unit"] == "s"           # seconds, not ratio


def test_auto_eval_typed_units_not_ratio_clamped():
    """fps/throughput/latency_ms keep their scale — no 0..1 clamping."""
    body = _analyze({
        "requirements.txt": "scikit-learn\n",
        "src/model.py": "from sklearn.ensemble import RandomForestClassifier\n",
        "evaluate.py": (
            "print('fps: 24')\n"
            "print('throughput: 850')\n"
            "print('latency_ms: 420')\n"
        ),
    })
    by_name = {m["name"]: m for m in _auto_metrics(body["analysis"])}
    assert by_name["FPS (auto-eval)"]["value"] == 24 and by_name["FPS (auto-eval)"]["unit"] == "fps"
    assert by_name["Throughput (auto-eval)"]["value"] == 850 and by_name["Throughput (auto-eval)"]["unit"] == "rps"
    assert by_name["Latency (auto-eval)"]["value"] == 420 and by_name["Latency (auto-eval)"]["unit"] == "ms"


def test_auto_eval_junk_output_adds_recommendation_not_values():
    body = _analyze({
        "evaluate.py": "print('all systems operational')\n",
    })
    assert _auto_metrics(body["analysis"]) == []
    recs = " ".join(body["analysis"]["recommendations"])
    assert "Auto-eval" in recs and "accuracy" in recs


def test_auto_eval_no_script_nothing_happens():
    body = _analyze({
        "requirements.txt": "scikit-learn\n",
        "train.py": "print('training')\n",
    })
    assert _auto_metrics(body["analysis"]) == []
    assert not any(r.startswith("Auto-eval") for r in body["analysis"]["recommendations"])


def test_auto_eval_broken_script_adds_failure_recommendation():
    body = _analyze({
        "evaluate.py": "raise SystemExit(3)\n",
    })
    assert _auto_metrics(body["analysis"]) == []
    assert any("Auto-eval" in r for r in body["analysis"]["recommendations"])


def test_auto_eval_timeout_kills_runaway_script(monkeypatch):
    class FakeSettings:
        auto_eval_timeout = 2
        auto_eval_active = True

    from app.services import auto_eval as mod
    monkeypatch.setattr(mod, "get_settings", lambda: FakeSettings())

    body = _analyze({
        "evaluate.py": "while True:\n    pass\n",
    })
    assert _auto_metrics(body["analysis"]) == []
    assert any("stopped after" in r for r in body["analysis"]["recommendations"])


def test_auto_eval_percent_scale_normalized():
    body = _analyze({
        "evaluate.py": "print('accuracy = 91%')\n",
    })
    auto = _auto_metrics(body["analysis"])
    assert auto and abs(auto[0]["value"] - 0.91) < 1e-6
