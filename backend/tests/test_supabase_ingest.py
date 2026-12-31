"""Supabase Connect: user grants access → ProjectIQ auto-ingests their Storage
media class-folders during analysis and auto-benchmarks them. Zero manual
steps after connecting. Vault model: encrypted, per-user, DELETE disconnects.
"""
import io
import zipfile

import numpy as np
import pytest
from fastapi.testclient import TestClient

client = TestClient(app := __import__("app.main", fromlist=["app"]).app)


class FakeStorageFrom:
    def __init__(self, bucket: str, tree: dict[str, bytes]):
        self.bucket = bucket
        self.tree = tree

    def list(self, path: str = ""):
        out = []
        seen_dirs = set()
        for key, data in self.tree.items():
            parts = key.split("/")
            if path == "":
                if len(parts) == 1:
                    out.append({"name": parts[0], "id": "f", "metadata": {"size": len(data)}})
                else:
                    seen_dirs.add(parts[0])
            elif path == parts[0] and len(parts) == 2:
                out.append({"name": parts[1], "id": "f", "metadata": {"size": len(data)}})
        for d in sorted(seen_dirs):
            out.insert(0, {"name": d, "id": None, "metadata": None})
        return out

    def download(self, path: str):
        if path not in self.tree:
            raise IOError("missing")
        return self.tree[path]


class FakeStorage:
    def __init__(self, tree: dict[str, bytes]):
        self.tree = tree

    def list_buckets(self):
        return [{"name": "voice-samples", "id": "b"}]

    def from_(self, bucket: str):
        return FakeStorageFrom(bucket, self.tree)


class FakeClient:
    def __init__(self, url: str, key: str):
        FakeClient.last_url, FakeClient.last_key = url, key
        self.storage = FakeStorage(_TREE)


class FakeFlatStorageFrom(FakeStorageFrom):
    def list(self, path: str = ""):
        out = []
        for key, data in self.tree.items():
            if path == "":
                out.append({"name": key, "id": "f", "metadata": {"size": len(data)}})
        return out


class FakeFlatStorage(FakeStorage):
    def from_(self, bucket: str):
        return FakeFlatStorageFrom(bucket, self.tree)


class FlatFakeClient(FakeClient):
    def __init__(self, url: str, key: str):
        self.storage = FakeFlatStorage(_FLAT_TREE)


def _wav_bytes(freq: float) -> bytes:
    from scipy.io import wavfile

    sr = 8000
    t = np.linspace(0, 1.0, sr, endpoint=False)
    wav = 0.5 * np.sin(2 * np.pi * freq * t)
    buf = io.BytesIO()
    wavfile.write(buf, sr, (wav * 32767).astype(np.int16))
    return buf.getvalue()


_TREE = {f"{p}/c{i}.wav": _wav_bytes(300.0 if p == "alice" else 850.0) for p in ("alice", "bob") for i in range(5)}

# flat storage: no folders at all, classes only from filename prefixes
_FLAT_TREE = {f"{p}_c{i}.wav": _wav_bytes(300.0 if p == "carol" else 950.0) for p in ("carol", "dave") for i in range(5)}


@pytest.fixture()
def fake_supabase(monkeypatch):
    from app.services import supabase_ingest as mod

    monkeypatch.setattr(mod, "_client", lambda url, key: FakeClient(url, key))
    return mod


def test_connect_stores_and_probes(fake_supabase):
    r = client.post("/api/v1/supabase/connect", json={"url": "https://abcd.supabase.co", "service_key": "eyJservice-role-key-0000000000"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["connected"] is True
    assert body["buckets"][0]["name"] == "voice-samples"
    assert body["buckets"][0]["classes"] == {"alice": 5, "bob": 5}
    assert "••••" in body["url_masked"]

    st = client.get("/api/v1/supabase/status").json()
    assert st["connected"] is True and st["buckets"]


def test_bad_url_rejected(fake_supabase):
    r = client.post("/api/v1/supabase/connect", json={"url": "http://localhost:54321", "service_key": "eyJservice-role-key-0000000000"})
    assert r.status_code == 400


def test_ingest_then_benchmark_end_to_end(fake_supabase):
    # connect first (vault lives in-process, same as tests' TestClient)
    client.post("/api/v1/supabase/connect", json={"url": "https://abcd.supabase.co", "service_key": "eyJservice-role-key-0000000000"})

    # audio-capable repo with NO local data — samples come from connected Supabase
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("app.py", "import speech_recognition\nimport pyaudio\ndef enroll():\n    return 1\n")
    r = client.post("/api/v1/analyze", files={"file": ("p.zip", buf.getvalue(), "application/zip")}, data={"name": "sb ingest project"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("supabase_ingest", {}).get("files", 0) >= 10
    bm = [m for m in body["analysis"]["metrics"] if m["name"].endswith(" (benchmark)")]
    assert bm, "ingested samples must be auto-benchmarked"
    acc = next(m for m in bm if m["name"] == "Accuracy (benchmark)")
    assert acc["value"] >= 0.7
    assert "not the project's own model" in acc["methodology"].lower()
    # bucket is now bound to this project
    st = client.get("/api/v1/supabase/status").json()
    assert st["bound"] and st["bound"]["project_id"] == body["project"]["id"]


def test_disconnect_stops_ingest(fake_supabase):
    client.post("/api/v1/supabase/connect", json={"url": "https://abcd.supabase.co", "service_key": "eyJservice-role-key-0000000000"})
    assert client.delete("/api/v1/supabase/connect").json()["ok"] is True
    st = client.get("/api/v1/supabase/status").json()
    assert st["connected"] is False and st["buckets"] == []


def test_flat_storage_filenames_infer_classes(fake_supabase, monkeypatch):
    from app.services import supabase_ingest as mod

    monkeypatch.setattr(mod, "_client", lambda url, key: FlatFakeClient(url, key))
    r = client.post("/api/v1/supabase/connect", json={"url": "https://abcd.supabase.co", "service_key": "eyJservice-role-key-0000000000"})
    assert r.status_code == 200, r.text
    body = r.json()
    classes = body["buckets"][0]["classes"]
    assert classes == {"carol": 5, "dave": 5}, "flat filenames must infer classes"

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("app.py", "import speech_recognition\nx = 1\n")
    r = client.post("/api/v1/analyze", files={"file": ("p.zip", buf.getvalue(), "application/zip")}, data={"name": "flat ingest"})
    assert r.status_code == 200, r.text
    bm = [m for m in r.json()["analysis"]["metrics"] if m["name"].endswith(" (benchmark)")]
    assert bm and next(m for m in bm if m["name"] == "Accuracy (benchmark)")["value"] >= 0.7


def test_non_audio_repo_never_ingests(fake_supabase):
    """Generic repo (no audio/face signals) must NOT pull connected samples."""
    client.post("/api/v1/supabase/connect", json={"url": "https://abcd.supabase.co", "service_key": "eyJservice-role-key-0000000000"})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("app.py", "x = 1\n")
    r = client.post("/api/v1/analyze", files={"file": ("p.zip", buf.getvalue(), "application/zip")}, data={"name": "plain notes app"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert "supabase_ingest" not in body
    assert not [m for m in body["analysis"]["metrics"] if m["name"].endswith(" (benchmark)")]
    assert client.get("/api/v1/supabase/status").json()["bound"] is None


def test_bucket_binds_to_first_media_project(fake_supabase):
    """Two media-capable projects: the bucket belongs to the first one only."""
    client.post("/api/v1/supabase/connect", json={"url": "https://abcd.supabase.co", "service_key": "eyJservice-role-key-0000000000"})
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as zf:
        zf.writestr("a.py", "import pyaudio\ndef enroll():\n    return 1\n")
    r1 = client.post("/api/v1/analyze", files={"file": ("a.zip", zbuf.getvalue(), "application/zip")}, data={"name": "voice app one"})
    assert r1.status_code == 200 and r1.json().get("supabase_ingest")
    pid1 = r1.json()["project"]["id"]

    # second audio-capable project: blocked by binding + no benchmark
    r2 = client.post("/api/v1/analyze", files={"file": ("a.zip", zbuf.getvalue(), "application/zip")}, data={"name": "voice app two"})
    assert r2.status_code == 200
    assert "supabase_ingest" not in r2.json()
    assert not [m for m in r2.json()["analysis"]["metrics"] if m["name"].endswith(" (benchmark)")]

    # owner still re-ingests on rerun (keeps its benchmark)
    rr = client.post(f"/api/v1/projects/{pid1}/rerun")
    assert rr.status_code == 200, rr.text
    assert [m for m in rr.json()["analysis"]["metrics"] if m["name"].endswith(" (benchmark)")]


def test_cleanup_removes_borrowed_samples_only(tmp_path, fake_supabase):
    from app.services import supabase_ingest as mod

    (tmp_path / "eval_data" / "harsh").mkdir(parents=True)
    (tmp_path / "eval_data" / "harsh" / "h1.wav").write_bytes(b"x")
    (tmp_path / "eval_data" / "yash").mkdir()
    (tmp_path / "eval_data" / "yash" / "y1.wav").write_bytes(b"x")

    # bound to another project whose bucket classes match -> delete
    mod._bound["anon_test"] = {"project_id": "pj_owner", "project_name": "Upastithi", "classes": ["harsh", "yash"]}
    assert mod.cleanup_for("anon_test", tmp_path, "pj_other") is True
    assert not (tmp_path / "eval_data").exists()

    # repo's OWN committed classes (different names) are never touched
    (tmp_path / "eval_data" / "spk_a").mkdir(parents=True)
    mod._bound["anon_test"] = {"project_id": "pj_owner", "project_name": "U", "classes": ["harsh", "yash"]}
    assert mod.cleanup_for("anon_test", tmp_path, "pj_other") is False
    assert (tmp_path / "eval_data" / "spk_a").exists()
    mod._bound.pop("anon_test", None)


def test_modality_signals_scope():
    from app.services import supabase_ingest as mod

    up = mod.modality_signals(["app/main.py", "app/voice_module.py"], ["import pyaudio\n# attendance marking", ""], "upastithi")
    assert up["audio"] is True
    doc = mod.modality_signals(["main.py", "api.py"], ["from fastapi import FastAPI\n# doctor appointments", ""], "doctalk")
    assert doc["audio"] is False and doc["image"] is False
    face = mod.modality_signals(["face_engine.py"], ["import face_recognition"], "anyapp")
    assert face["image"] is True


def test_local_flat_files_infer_classes(tmp_path):
    """Repo with flat root files harsh_c1.wav... auto-groups by prefix."""
    from scipy.io import wavfile

    root = tmp_path
    sr = 8000
    t = np.linspace(0, 1.0, sr, endpoint=False)
    for cls, freq in (("hari", 300.0), ("sita", 900.0)):
        for i in range(4):
            wav = 0.5 * np.sin(2 * np.pi * freq * t + i)
            buf = io.BytesIO()
            wavfile.write(buf, sr, (wav * 32767).astype(np.int16))
            (root / f"{cls}_c{i}.wav").write_bytes(buf.getvalue())

    from app.services.auto_benchmark import _audio_dataset
    got, failed = _audio_dataset(root)
    assert got is not None and failed == 0
    X, y, n, k = got
    assert n == 8 and k == 2


def test_m4a_without_converter_yields_actionable_recommendation(tmp_path, monkeypatch):
    """m4a files + no ffmpeg/afconvert -> honest recommendation, no fake numbers."""
    import shutil as _shutil

    for cls in ("harsh", "yash"):
        for i in range(3):
            (tmp_path / "eval_data" / cls).mkdir(parents=True, exist_ok=True)
            (tmp_path / "eval_data" / cls / f"{cls.lower()}_{i}.m4a").write_bytes(b"\x00\x00\x00\x20ftypM4A fake")

    from app.services import auto_benchmark as mod
    monkeypatch.setattr(_shutil, "which", lambda name: None)

    got, failed = mod._audio_dataset(tmp_path)
    assert got is None and failed >= 6

    # via maybe_benchmark: recommendation must appear
    from app.models.schemas import AnalysisSummary, Project, ProjectCategory
    p = Project(name="m4a test", category=ProjectCategory.other)
    a = AnalysisSummary(project_id=p.id, status="completed", detected_category="other")
    r = mod.maybe_benchmark(p, a, "user_test", tmp_path)
    assert r["status"] == "audio_undecodable"
    assert any("brew install ffmpeg" in x for x in a.recommendations)
