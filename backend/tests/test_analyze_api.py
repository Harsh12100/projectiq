"""End-to-end API tests incl. the honesty contract on every emitted metric."""
import io
import zipfile

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _zip_bytes(entries: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
    return buf.getvalue()


def _assert_honesty_contract(metrics):
    """Every metric must carry evidence fields; not_measured never has a value."""
    for m in metrics:
        assert m["methodology"], f"metric {m['name']} missing methodology"
        assert m["verification_status"] in {
            "automatically_detected", "experimentally_measured", "user_provided", "estimated", "not_measured",
        }
        if m["verification_status"] == "not_measured":
            assert m["value"] is None, f"not_measured metric {m['name']} carries a value: {m['value']}"
            assert "not measured" in m["methodology"].lower() or "requires" in m["methodology"].lower()


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_zip_analysis_ml_project():
    data = _zip_bytes({
        "requirements.txt": "scikit-learn\npandas\n",
        "train.py": "from sklearn.ensemble import RandomForestClassifier\nfrom sklearn.model_selection import train_test_split\nimport pandas as pd\n",
        "data/sample.csv": "age,income,churn\n34,52000,0\n41,61000,1\n29,47000,0\n",
        "results/metrics.json": '{"accuracy": 0.91, "roc_auc": 0.88}',
        "src/app.py": "x = 1\n",
        "tests/test_train.py": "def test_shapes():\n    assert True\n",
    })
    r = client.post("/api/v1/analyze", files={"file": ("churn_project.zip", data, "application/zip")}, data={"name": "churn project"})
    assert r.status_code == 200, r.text
    body = r.json()
    project = body["project"]
    analysis = body["analysis"]
    assert project["category"] == "ml"
    assert project["is_synthetic"] is False
    names = {m["name"] for m in analysis["metrics"]}
    # measured dataset facts
    assert any("Dataset records" in n for n in names)
    # committed results read as user_provided, never as measured
    committed = [m for m in analysis["metrics"] if "committed results" in m["name"]]
    assert committed and all(m["verification_status"] == "user_provided" for m in committed)
    # unmeasurable ML metrics are not_measured with explanations
    for m in analysis["metrics"]:
        if m["value"] is None:
            assert m["verification_status"] == "not_measured"
            assert len(m["methodology"]) > 20
    _assert_honesty_contract(analysis["metrics"])
    assert analysis["code_quality"]["has_tests"] is True


def test_zip_analysis_backend_project():
    data = _zip_bytes({
        "requirements.txt": "fastapi\nuvicorn\n",
        "main.py": "from fastapi import FastAPI\napp = FastAPI()\n\n@app.get('/healthz')\ndef h():\n    return {'ok': True}\n\n@app.post('/items')\ndef create():\n    return {'id': 1}\n",
    })
    r = client.post("/api/v1/analyze", files={"file": ("api.zip", data, "application/zip")})
    assert r.status_code == 200
    body = r.json()
    assert body["project"]["category"] == "backend"
    endpoints = body["analysis"]["architecture"]["api_endpoints"]
    assert {e["path"] for e in endpoints} == {"/healthz", "/items"}
    latency = [m for m in body["analysis"]["metrics"] if "latency" in m["name"].lower()]
    assert latency and all(m["value"] is None for m in latency)


def test_manual_analysis_no_code():
    r = client.post("/api/v1/analyze/manual", json={
        "name": "my idea", "description": "A planner app.", "category": "auto",
    })
    assert r.status_code == 200
    body = r.json()
    assert body["project"]["category"] == "other"
    _assert_honesty_contract(body["analysis"]["metrics"])


def test_manual_analysis_with_code():
    r = client.post("/api/v1/analyze/manual", json={
        "name": "mini api",
        "description": "FastAPI service",
        "category": "auto",
        "code_files": [{"path": "main.py", "content": "from fastapi import FastAPI\napp=FastAPI()\n@app.get('/x')\ndef x(): return 1\n"}],
    })
    assert r.status_code == 200
    assert r.json()["project"]["category"] == "backend"


def test_metrics_endpoint_and_bullets():
    data = _zip_bytes({
        "requirements.txt": "fastapi\n",
        "main.py": "from fastapi import FastAPI\napp=FastAPI()\n@app.get('/a')\ndef a(): return 1\n",
    })
    r = client.post("/api/v1/analyze", files={"file": ("x.zip", data, "application/zip")})
    body = r.json()
    pid = body["project"]["id"]
    aid = body["analysis"]["id"]

    m = client.get(f"/api/v1/analyses/{aid}/metrics")
    assert m.status_code == 200
    _assert_honesty_contract(m.json()["metrics"])

    b = client.post(f"/api/v1/projects/{pid}/bullets", json={})
    assert b.status_code == 200
    bullets = b.json()["bullets"]
    assert 3 <= len(bullets) <= 5
    for bl in bullets:
        assert len(bl["bullet_text"]) > 30
        assert bl["metrics_used"] is not None

    # bullet edit
    bid = bullets[0]["id"]
    p = client.patch(f"/api/v1/bullets/{bid}", json={"bullet_text": "Edited bullet text."})
    assert p.status_code == 200 and p.json()["bullet"]["is_edited"] is True

    # list
    lb = client.get(f"/api/v1/projects/{pid}/bullets")
    assert lb.status_code == 200


def test_rerun_and_delete():
    data = _zip_bytes({"requirements.txt": "fastapi\n", "main.py": "from fastapi import FastAPI\napp=FastAPI()\n@app.get('/z')\ndef z(): return 1\n"})
    r = client.post("/api/v1/analyze", files={"file": ("y.zip", data, "application/zip")})
    pid = r.json()["project"]["id"]
    rer = client.post(f"/api/v1/projects/{pid}/rerun")
    assert rer.status_code == 200
    assert rer.json()["analysis"]["status"] == "completed"

    d = client.delete(f"/api/v1/projects/{pid}")
    assert d.status_code == 200
    assert client.get(f"/api/v1/projects/{pid}").status_code == 404


def test_benchmark_honest_501():
    data = _zip_bytes({"requirements.txt": "fastapi\n", "main.py": "from fastapi import FastAPI\napp=FastAPI()\n@app.get('/q')\ndef q(): return 1\n"})
    r = client.post("/api/v1/analyze", files={"file": ("b.zip", data, "application/zip")})
    pid = r.json()["project"]["id"]
    b = client.post(f"/api/v1/projects/{pid}/benchmarks", json={"benchmark_type": "latency"})
    assert b.status_code == 501
    detail = b.json()["detail"].lower()
    assert "benchmark" in detail and ("don't" in detail or "not" in detail)  # honest refusal, no fabricated data


def test_dashboard():
    r = client.get("/api/v1/dashboard")
    assert r.status_code == 200
    body = r.json()
    assert body["total_projects"] >= 1
    assert "category_distribution" in body


def test_github_repos_requires_connection():
    r = client.get("/api/v1/github/repos")
    assert r.status_code == 400
    assert "connect" in r.json()["detail"].lower()


def test_github_status_disconnected():
    r = client.get("/api/v1/github/status")
    assert r.status_code == 200
    body = r.json()
    assert body["connected"] is False
    assert body["username"] is None


def test_github_analyze_validates_full_name():
    # invalid formats are rejected BEFORE any network call
    for bad in ("", "just-a-name", "../evil", "a/b/c/d", "a//b"):
        r = client.post("/api/v1/github/analyze", json={"full_name": bad})
        assert r.status_code == 400, bad


def test_bad_upload_rejected():
    r = client.post("/api/v1/analyze", files={"file": ("virus.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 400
