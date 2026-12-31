"""Eval runner: stdout/JSON parsing + POST /projects/{id}/eval-results route.

Honesty checks: only known keys are accepted, values normalize to ratio
scale, provenance (command + local-execution wording) is stored, and
re-submission REPLACES previous executed metrics instead of duplicating.
"""
import io
import zipfile

from fastapi.testclient import TestClient

from app.main import app
from app.services.eval_parse import parse_json_metrics, parse_stdout_metrics

client = TestClient(app)


def _zip_bytes(entries: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
    return buf.getvalue()


def _make_ml_project() -> str:
    data = _zip_bytes({
        "requirements.txt": "scikit-learn\npandas\n",
        "train.py": "from sklearn.ensemble import RandomForestClassifier\n",
        "data/sample.csv": "age,income,churn\n34,52000,0\n41,61000,1\n29,47000,0\n",
    })
    r = client.post(
        "/api/v1/analyze",
        files={"file": ("eval_project.zip", data, "application/zip")},
        data={"name": "eval runner project"},
    )
    assert r.status_code == 200, r.text
    return r.json()["project"]["id"]


# ---------- parser ----------

def test_parse_stdout_basic():
    assert parse_stdout_metrics("accuracy: 0.91") == {"accuracy": 0.91}


def test_parse_stdout_percent_and_bare_percent():
    assert parse_stdout_metrics("Test accuracy = 91%") == {"test_accuracy": 0.91}
    assert parse_stdout_metrics("accuracy: 91") == {"accuracy": 0.91}


def test_parse_stdout_aliases_and_noise():
    text = "n_estimators: 200\nF1-score: 0.83\nroc_auc = 0.88\nbest_score: 0.9456"
    out = parse_stdout_metrics(text)
    assert out == {"f1": 0.83, "roc_auc": 0.88, "best_score": 0.9456}


def test_parse_stdout_rejects_out_of_range_and_unknown():
    assert parse_stdout_metrics("accuracy: 2731") == {}
    assert parse_stdout_metrics("loss: 0.42") == {}


def test_parse_json_nested():
    assert parse_json_metrics({"cv": {"results": {"roc_auc": 0.88}}, "f1": 0.83}) == {
        "roc_auc": 0.88,
        "f1": 0.83,
    }


# ---------- route ----------

def test_eval_results_recorded_as_measured():
    pid = _make_ml_project()
    r = client.post(
        f"/api/v1/projects/{pid}/eval-results",
        json={
            "metrics": {"accuracy": 91, "f1": 0.83},
            "command": "python evaluate.py",
            "stdout_excerpt": "accuracy: 0.94\nf1: 0.83",
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    names = {m["name"]: m for m in body["metrics"]}
    # stdout re-parse wins over posted raw values
    assert names["Accuracy (executed)"]["value"] == 0.94
    assert names["Accuracy (executed)"]["verification_status"] == "experimentally_measured"
    assert names["F1-score (executed)"]["value"] == 0.83
    acc = names["Accuracy (executed)"]
    assert "user's machine" in acc["methodology"] or "user" in acc["methodology"].lower()
    assert "python evaluate.py" in acc["methodology"]
    assert acc["reproducibility"] == "python evaluate.py"


def test_eval_results_replace_on_rerun():
    pid = _make_ml_project()
    for acc in ("0.91", "0.95"):
        r = client.post(
            f"/api/v1/projects/{pid}/eval-results",
            json={"metrics": {"accuracy": float(acc)}, "command": "python evaluate.py", "stdout_excerpt": f"accuracy: {acc}"},
        )
        assert r.status_code == 200, r.text
    aid = r.json()["metrics"][0]["analysis_id"]
    m = client.get(f"/api/v1/analyses/{aid}/metrics").json()["metrics"]
    accs = [x for x in m if x["name"] == "Accuracy (executed)"]
    assert len(accs) == 1, "re-run must replace, not duplicate"
    assert accs[0]["value"] == 0.95


def test_eval_results_unknown_project_404():
    r = client.post("/api/v1/projects/pj_doesnotexist/eval-results", json={"metrics": {"accuracy": 0.9}})
    assert r.status_code == 404


def test_eval_results_no_metrics_422():
    pid = _make_ml_project()
    r = client.post(f"/api/v1/projects/{pid}/eval-results", json={"metrics": {}})
    assert r.status_code == 422
    r = client.post(f"/api/v1/projects/{pid}/eval-results", json={"metrics": {"loss": 0.42}})
    assert r.status_code == 422
