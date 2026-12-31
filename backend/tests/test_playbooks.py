"""Project-type playbook tests: selection, exact matching, API surface.

Honesty contract carries over: a priority without a matching metric renders
as not_measured with guidance — never a fabricated value.
"""
import io
import zipfile

from fastapi.testclient import TestClient

from app.main import app
from app.services.interview_lines import EVAL_SKELETONS, INTERVIEW
from app.services.playbooks import PLAYBOOKS, build_priority, match_metric, select_playbook

client = TestClient(app)


def _metric(name: str, value=None, unit="ratio"):
    """Lightweight stand-in with the Metric fields the matcher reads."""
    from app.models.schemas import Metric, VerificationStatus

    return Metric(
        analysis_id="an_test", project_id="pj_test", name=name, value=value, unit=unit,
        methodology="test methodology for " + name,
        verification_status=VerificationStatus.experimentally_measured if value is not None
        else VerificationStatus.not_measured,
    )


# ---------------------------------------------------------- selection

def test_biometric_detected_from_face_plus_voice_files():
    files = ["app/face_engine.py", "app/voice_enroll.py", "app/attendance_api.py",
             "requirements.txt", "README.md"]
    readme = "Upastithi — face + voice biometric attendance with anti-spoofing liveness checks."
    assert select_playbook("ml", files, readme) == "biometric"


def test_category_mapping_backend_and_frontend():
    assert select_playbook("backend", ["main.py"], "") == "api"
    assert select_playbook("frontend", ["App.tsx"], "") == "web"
    assert select_playbook("ml", ["train.py"], "") == "ml"
    assert select_playbook("zzz_unknown", ["x.txt"], "") == "generic"


def test_voice_alone_is_not_biometric():
    # single-modality audio project without attendance/biometric words
    files = ["asr_model.py", "audio_loader.py"]
    assert select_playbook("ml", files, "speech to text model") == "ml"


def test_voice_attendance_app_is_biometric_without_face():
    # Upastithi-style: voice-capable + attendance domain words in README
    files = ["app/main.py", "app/voice_module.py"]
    assert select_playbook("ml", files, "Upastithi biometric attendance app") == "biometric"
    # grades app with attendance word but NO face/voice signal stays non-biometric
    assert select_playbook("backend", ["main.py"], "school attendance and grades portal") == "api"


# ---------------------------------------------------------- matching

def test_match_is_exact_not_prefix():
    bench = _metric("Accuracy (benchmark)", 0.83)
    model = _metric("Accuracy (auto-eval)", 0.91)
    assert match_metric(["accuracy (benchmark)"], [bench, model]) is bench
    assert match_metric(["accuracy", "accuracy (auto-eval)"], [bench, model]) is model
    # FAR alias must not match some unrelated name containing 'far'
    assert match_metric(["far"], [bench]) is None


def test_build_priority_biometric_upastithi_shape():
    from app.models.schemas import AnalysisSummary, ProjectCategory

    a = AnalysisSummary(project_id="pj_t", status="completed",
                        detected_category=ProjectCategory.ml, playbook_key="biometric")
    metrics = [_metric("Accuracy (benchmark)", 0.83), _metric("F1-score (benchmark)", 0.78),
               _metric("Type-hint coverage", 0.0), _metric("Test-to-code ratio", 0.0)]
    out = build_priority(a, metrics)
    assert out["playbook"]["key"] == "biometric"
    labels = [i["label"] for i in out["items"]]
    # security-first ordering: identification + FAR lead, FAR before FRR
    assert labels[0] == "Identification accuracy"
    assert labels.index("False Accept Rate (FAR)") < labels.index("False Reject Rate (FRR)")
    # measured benchmark matched; FAR stays honest not_measured with guidance
    far = next(i for i in out["items"] if i["key"] == "far")
    assert far["status"] == "not_measured" and far["value"] is None
    assert "evaluate.py" in far["improve"]
    bench = next(i for i in out["items"] if i["key"] == "bench")
    assert bench["status"] == "measured" and abs(bench["value"] - 0.83) < 1e-9
    # every item explains what/why/how_much + carries an interview line template
    for i in out["items"]:
        assert i["what"] and i["why"] and i["how_much"] and i["weight"] in {"critical", "high", "medium", "low"}
        assert i["interview"] and "{value}" in i["interview"]


def test_interview_lines_cover_every_priority():
    for key, pb in PLAYBOOKS.items():
        for spec in pb["priorities"]:
            tpl = INTERVIEW.get(key, {}).get(spec["key"])
            assert tpl and "{value}" in tpl, f"missing interview line: {key}/{spec['key']}"


def test_eval_skeletons_per_playbook():
    bio = EVAL_SKELETONS["biometric"].replace('"', "'")
    assert "accuracy:" in bio and "far" in bio
    for key in ("ml", "cv", "api", "data"):
        assert EVAL_SKELETONS[key].strip(), f"empty skeleton for {key}"


def test_biometric_matches_auto_eval_security_names():
    """evaluate.py prints far/frr/eer/liveness/latency -> playbook cards fill."""
    from app.models.schemas import AnalysisSummary, ProjectCategory

    a = AnalysisSummary(project_id="pj_t", status="completed",
                        detected_category=ProjectCategory.ml, playbook_key="biometric")
    metrics = [
        _metric("Accuracy (auto-eval)", 0.93),
        _metric("FAR (auto-eval)", 0.02),
        _metric("FRR (auto-eval)", 0.05),
        _metric("EER (auto-eval)", 0.03),
        _metric("Liveness catch rate (auto-eval)", 0.90),
        _metric("Latency (auto-eval)", 0.42, unit="s"),
    ]
    out = build_priority(a, metrics)
    by = {i["key"]: i for i in out["items"]}
    assert by["identification"]["status"] == "measured" and abs(by["identification"]["value"] - 0.93) < 1e-9
    assert by["far"]["status"] == "measured" and abs(by["far"]["value"] - 0.02) < 1e-9
    assert by["frr"]["status"] == "measured"
    assert by["eer"]["status"] == "measured"
    assert by["liveness"]["status"] == "measured"
    assert by["latency"]["status"] == "measured" and by["latency"]["unit"] == "s"
    # critical cards lead even when partially measured
    assert by["identification"]["weight"] == "critical" and by["far"]["weight"] == "critical"


def test_every_playbook_complete():
    for key, pb in PLAYBOOKS.items():
        assert pb["title"] and pb["headline"]
        assert len(pb["priorities"]) >= 5
        for spec in pb["priorities"]:
            assert spec["aliases"], f"{key}/{spec['key']} has no aliases"
            assert spec["weight"] in {"critical", "high", "medium", "low"}


# ---------------------------------------------------------- API surface

def _analyze_zip(entries: dict[str, str], name="pbtest"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for n, c in entries.items():
            zf.writestr(n, c)
    files = [("file", ("pb.zip", buf.getvalue(), "application/zip"))]
    r = client.post("/api/v1/analyze", files=files, data={"name": name})
    assert r.status_code == 200, r.text
    return r.json()


def test_priority_endpoint_benchmark_project():
    res = _analyze_zip({
        "requirements.txt": "scikit-learn\nnumpy\n",
        "eval_data/cat/a1.wav": "x", "eval_data/cat/a2.wav": "x",
        "eval_data/dog/b1.wav": "x", "eval_data/dog/b2.wav": "x",
    })
    pid, aid = res["project"]["id"], res["analysis"]["id"]
    r = client.get(f"/api/v1/analyses/{aid}/priority")
    assert r.status_code == 200
    body = r.json()
    assert body["playbook"]["key"] in PLAYBOOKS
    assert body["items"] and body["total"] == len(body["items"])
    for it in body["items"]:
        assert {"what", "why", "how_much", "improve", "weight", "status"} <= set(it)
        if it["status"] == "not_measured":
            assert it["value"] is None
