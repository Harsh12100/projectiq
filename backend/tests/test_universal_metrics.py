"""Universal metrics: EVERY project gets measured engineering numbers
(dependencies, test ratio, docs depth, CI, env config, type hints, comment
density, TODO debt, structure) regardless of category — all automatically_
detected from real file artifacts, never estimated.
"""
import io
import zipfile

from fastapi.testclient import TestClient

client = TestClient(app := __import__("app.main", fromlist=["app"]).app)


def _zip_bytes(entries: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
    return buf.getvalue()


def _metric_map(analysis: dict) -> dict[str, dict]:
    return {m["name"]: m for m in analysis["metrics"]}


def _analyze(entries: dict[str, str], name: str = "universal project") -> dict:
    r = client.post(
        "/api/v1/analyze",
        files={"file": ("project.zip", _zip_bytes(entries), "application/zip")},
        data={"name": name},
    )
    assert r.status_code == 200, r.text
    return r.json()


def test_web_project_gets_numbers_no_dataset_needed():
    """A pure frontend repo with NO data still yields measured numbers."""
    body = _analyze({
        "package.json": '{"name":"w","dependencies":{"react":"^18","next":"^14"},"devDependencies":{"tailwind":"^3"}}',
        "app/page.tsx": "export default function P(){ return <div>hi</div> }\n",
        "app/layout.tsx": "export default function L({children}){ return <html>{children}</html> }\n",
        "components/Header.tsx": "export const H = () => <header>nav</header>\n",
        "README.md": "# Widget\n\n## Install\n\nRun npm install.\n\n## Usage\n\nImport and go.\n",
        ".github/workflows/ci.yml": "on: [push]\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n",
        "app/globals.css": "body { color: black; }\n",
    }, name="web only project")
    m = _metric_map(body["analysis"])
    assert "Declared dependencies" in m and m["Declared dependencies"]["value"] == 3
    assert m["Declared dependencies"]["verification_status"] == "automatically_detected"
    assert "README documentation depth" in m and m["README documentation depth"]["value"] > 10
    assert "CI/CD pipeline files" in m and m["CI/CD pipeline files"]["value"] == 1
    assert "Project structure" in m
    assert m["Project structure"]["verification_status"] == "automatically_detected"


def test_python_project_type_hints_and_test_ratio():
    body = _analyze({
        "requirements.txt": "fastapi==0.115\nuvicorn==0.34\n",
        "src/core.py": (
            "def add(a: int, b: int) -> int:\n"
            "    return a + b\n\n"
            "def mul(x: float, y: float) -> float:\n"
            "    return x * y\n\n"
            "def untyped(a, b):\n"
            "    return a + b\n"
        ),
        "src/util.py": "import os\n\nkey = os.environ.get('KEY', 'x')\n",
        "tests/test_core.py": "from src.core import add\n\ndef test_add():\n    assert add(1, 2) == 3\n",
        # TODO marker:
        "src/notes.py": "# TODO: refactor\nx = 1\n",
    })
    m = _metric_map(body["analysis"])
    assert "Type-hint coverage" in m
    assert abs(m["Type-hint coverage"]["value"] - (2 / 3)) < 0.01
    assert "Test-to-code ratio" in m and m["Test-to-code ratio"]["value"] > 0
    assert "TODO/FIXME markers" in m and m["TODO/FIXME markers"]["value"] == 1
    assert "Environment-based configuration" in m and m["Environment-based configuration"]["value"] >= 1
    assert "Declared dependencies" in m and m["Declared dependencies"]["value"] == 2


def test_empty_repo_still_gets_structure_and_ci_metrics():
    body = _analyze({"main.py": "print('hi')\n"})
    m = _metric_map(body["analysis"])
    assert "Project structure" in m
    assert "CI/CD pipeline files" in m  # zero is still a measured fact
    assert "TODO/FIXME markers" in m


def test_honesty_contract_on_universal_metrics():
    from tests.test_analyze_api import _assert_honesty_contract  # reuse
    body = _analyze({
        "requirements.txt": "flask\n",
        "app.py": "from flask import Flask\nprint('x')  # TODO cleanup\n",
        "README.md": "# App\n",
    })
    _assert_honesty_contract(body["analysis"]["metrics"])
