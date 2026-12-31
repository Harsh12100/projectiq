"""Auto-benchmark media support: committed IMAGE folders and AUDIO folders get
benchmarked automatically (zero user steps), same honest labeling as CSV.
"""
import io
import zipfile

import numpy as np
from fastapi.testclient import TestClient

client = TestClient(app := __import__("app.main", fromlist=["app"]).app)


def _zip_bytes(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
    return buf.getvalue()


def _analyze(entries: dict[str, bytes], name: str = "media benchmark") -> dict:
    r = client.post(
        "/api/v1/analyze",
        files={"file": ("project.zip", _zip_bytes(entries), "application/zip")},
        data={"name": name},
    )
    assert r.status_code == 200, r.text
    return r.json()


def _bm(analysis: dict) -> dict[str, dict]:
    return {m["name"]: m for m in analysis["metrics"] if m["name"].endswith(" (benchmark)")}


def test_image_folders_benchmarked_automatically():
    from PIL import Image

    rng = np.random.default_rng(5)
    entries: dict[str, bytes] = {"README.md": b"faces dataset\n"}
    for cls, bias in (("cats", 40), ("dogs", 200)):
        for i in range(10):
            arr = rng.integers(bias - 25, bias + 25, size=(48, 48), dtype=np.uint8)
            buf = io.BytesIO()
            Image.fromarray(arr, mode="L").save(buf, format="PNG")
            entries[f"dataset/{cls}/img_{i}.png"] = buf.getvalue()

    body = _analyze(entries)
    bm = _bm(body["analysis"])
    assert "Accuracy (benchmark)" in bm
    assert bm["Accuracy (benchmark)"]["value"] >= 0.7  # classes are visually distinct
    meth = bm["Accuracy (benchmark)"]["methodology"].lower()
    assert "not the project's own model" in meth
    assert "2 class folders" in bm["Accuracy (benchmark)"]["methodology"]
    assert bm["Accuracy (benchmark)"]["verification_status"] == "experimentally_measured"


def test_audio_folders_benchmarked_automatically():
    from scipy.io import wavfile

    sr = 8000
    t = np.linspace(0, 1.0, sr, endpoint=False)
    entries: dict[str, bytes] = {"README.md": b"speaker clips\n"}
    for cls, freq in (("alice", 300.0), ("bob", 850.0)):
        for i in range(6):
            wav = 0.5 * np.sin(2 * np.pi * freq * t + i)
            buf = io.BytesIO()
            wavfile.write(buf, sr, (wav * 32767).astype(np.int16))
            entries[f"clips/{cls}/clip_{i}.wav"] = buf.getvalue()

    body = _analyze(entries)
    bm = _bm(body["analysis"])
    assert "Accuracy (benchmark)" in bm
    assert bm["Accuracy (benchmark)"]["value"] >= 0.7  # different frequencies separate cleanly
    meth = bm["Accuracy (benchmark)"]["methodology"].lower()
    assert "not the project's own model" in meth
    assert "audio folders" in bm["Accuracy (benchmark)"]["methodology"]


def test_generic_asset_folders_are_not_classes():
    from PIL import Image

    # images inside generic dirs (public/, assets/) with no class structure
    entries: dict[str, bytes] = {}
    for i in range(15):
        buf = io.BytesIO()
        arr = np.random.default_rng(i).integers(0, 255, size=(32, 32), dtype=np.uint8)
        Image.fromarray(arr, mode="L").save(buf, format="PNG")
        entries[f"public/icon_{i}.png"] = buf.getvalue()
    body = _analyze(entries)
    assert _bm(body["analysis"]) == {}


def test_csv_wins_over_media_when_both_present():
    from PIL import Image

    csv = "feat_a,feat_b,target\n" + "\n".join(
        f"{a:.3f},{b:.3f},{1 if a + b > 1 else 0}"
        for a, b in ((x * 0.01, (x * 0.37) % 1.0) for x in range(1, 120))
    )
    entries: dict[str, bytes] = {"data/dataset.csv": csv.encode()}
    for cls, bias in (("cats", 40), ("dogs", 200)):
        for i in range(10):
            arr = np.random.default_rng(i + bias).integers(bias - 20, bias + 20, size=(32, 32), dtype=np.uint8)
            buf = io.BytesIO()
            Image.fromarray(arr, mode="L").save(buf, format="PNG")
            entries[f"dataset/{cls}/img_{i}.png"] = buf.getvalue()

    body = _analyze(entries)
    meth = " ".join(m["methodology"] for m in body["analysis"]["metrics"] if m["name"].endswith(" (benchmark)"))
    assert "data/dataset.csv" in meth  # CSV path took priority
