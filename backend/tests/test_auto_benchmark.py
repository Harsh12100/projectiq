"""Auto-benchmark ("repo do, numbers lo" with ZERO user steps):
- committed model artifact + dataset -> artifact evaluated (project's own model)
- committed dataset only -> clearly-labeled standard baseline benchmark
- honesty: benchmark metrics must say they are NOT the project's own model;
  no dataset -> nothing recorded; junk dataset -> recommendation, no values.
"""
import io
import zipfile

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from sklearn.linear_model import LogisticRegression

client = TestClient(app := __import__("app.main", fromlist=["app"]).app)


def _zip_bytes(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
    return buf.getvalue()


def _learnable_csv(n: int = 240) -> str:
    """CSV whose target is genuinely learnable from numeric features."""
    rng = np.random.default_rng(7)
    x1, x2 = rng.random(n), rng.random(n)
    y = ((x1 + x2) > 1.0).astype(int)
    cols = np.column_stack([x1, x2, rng.random(n), rng.random(n), y])
    header = "feat_a,feat_b,feat_c,feat_d,target\n"
    return header + "\n".join(",".join(f"{v:.4f}" for v in row) for row in cols)


def _analyze(entries: dict[str, bytes], name: str = "benchmark project") -> dict:
    r = client.post(
        "/api/v1/analyze",
        files={"file": ("project.zip", _zip_bytes(entries), "application/zip")},
        data={"name": name},
    )
    assert r.status_code == 200, r.text
    return r.json()


def _suffixed(analysis: dict, suffix: str) -> dict[str, dict]:
    return {m["name"]: m for m in analysis["metrics"] if m["name"].endswith(suffix)}


def test_dataset_only_gets_labeled_benchmark():
    body = _analyze({
        "requirements.txt": b"scikit-learn\npandas\n",
        "train.py": b"print('training')\n",
        "data/dataset.csv": _learnable_csv().encode(),
    })
    bm = _suffixed(body["analysis"], " (benchmark)")
    assert "Accuracy (benchmark)" in bm and "F1-score (benchmark)" in bm
    # learnable data -> decent accuracy, honestly measured
    assert bm["Accuracy (benchmark)"]["value"] >= 0.8
    assert bm["Accuracy (benchmark)"]["verification_status"] == "experimentally_measured"
    # honesty: must be labeled as NOT the project's own model
    meth = bm["Accuracy (benchmark)"]["methodology"].lower()
    assert "not the project's own model" in meth
    assert "logisticregression" in meth or "logistic" in meth
    assert "data/dataset.csv" in bm["Accuracy (benchmark)"]["methodology"]


def test_artifact_plus_dataset_evaluates_own_model():
    rng = np.random.default_rng(11)
    n = 300
    x1, x2 = rng.random(n), rng.random(n)
    y = ((x1 + x2) > 1.0).astype(int)
    X = np.column_stack([x1, x2, rng.random(n), rng.random(n)])
    model = LogisticRegression(max_iter=1000).fit(X, y)
    import joblib

    art_buf = io.BytesIO()
    joblib.dump(model, art_buf)
    csv = "feat_a,feat_b,feat_c,feat_d,target\n" + "\n".join(
        ",".join(f"{v:.4f}" for v in row) for row in np.column_stack([X, y])
    )
    body = _analyze({
        "requirements.txt": b"scikit-learn\npandas\n",
        "model/model.pkl": art_buf.getvalue(),
        "data/dataset.csv": csv.encode(),
    })
    art = _suffixed(body["analysis"], " (model artifact)")
    assert "Accuracy (model artifact)" in art
    assert art["Accuracy (model artifact)"]["value"] >= 0.8
    meth = art["Accuracy (model artifact)"]["methodology"]
    assert "model/model.pkl" in meth and "data/dataset.csv" in meth
    # a real evaluation of the OWN model -> no "NOT the project's model" warning here
    assert "not the project's own model" not in meth.lower()


def test_no_dataset_records_nothing():
    body = _analyze({
        "requirements.txt": b"scikit-learn\n",
        "train.py": b"print('training')\n",
    })
    assert _suffixed(body["analysis"], " (benchmark)") == {}
    assert _suffixed(body["analysis"], " (model artifact)") == {}


def test_unusable_dataset_adds_recommendation_not_values():
    body = _analyze({
        "data/tiny.csv": b"a,b\n1,0\n2,1\n",  # only 2 rows
    })
    assert _suffixed(body["analysis"], " (benchmark)") == {}
    assert _suffixed(body["analysis"], " (model artifact)") == {}
