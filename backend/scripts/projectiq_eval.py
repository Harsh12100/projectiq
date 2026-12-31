#!/usr/bin/env python3
"""ProjectIQ eval runner — execute YOUR project's evaluation command, capture
the printed metrics, and record them in ProjectIQ as *measured* (with full
provenance: what command ran, where it ran, what was parsed).

Usage — run this INSIDE your project folder, with YOUR project's venv active:

    python ~/Desktop/projectiq-source/backend/scripts/projectiq_eval.py \
        --api http://localhost:8000 --project pj_xxxxxxxx \
        -- python evaluate.py

Everything after `--` is YOUR evaluation command (train + evaluate script).
Your script must either print metrics like:

    accuracy: 0.91
    Test accuracy = 91%
    f1: 0.83

or write a results file (metrics.json / results.json / eval_results.json) in
the current folder. Values are labelled "Measured (local execution)" in
ProjectIQ — honest provenance, no fabrication.

Options:
    --api       Base URL of your ProjectIQ backend (default http://localhost:8000)
    --project   ProjectIQ project id (pj_...) — shown on the project page URL
    --file      Skip execution; parse metrics from this JSON/text file instead
"""
from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

KEYS = {
    "test_accuracy": "test_accuracy",
    "accuracy": "accuracy",
    "roc_auc": "roc_auc",
    "roc-auc": "roc_auc",
    "auc": "auc",
    "f1_score": "f1",
    "f1-score": "f1",
    "f1": "f1",
    "precision": "precision",
    "recall": "recall",
    "best_score": "best_score",
    "mean_test_score": "mean_test_score",
}
LINE_RE = re.compile(
    r"(?P<key>[A-Za-z_][A-Za-z0-9_\- ]*?)\s*[:=]\s*(?P<val>-?\d+(?:\.\d+)?)\s*(?P<pct>%)?"
)
RESULT_FILES = ("metrics.json", "results.json", "eval_results.json", "cv_results.json", "evaluation.json")


def _canon(key: str):
    return KEYS.get(key.strip().lower().replace(" ", "_"))


def _norm(v: float, pct: bool):
    if pct and 0 < v <= 100:
        v /= 100.0
    elif not pct and 1 < v <= 100:
        v /= 100.0
    if v < 0 or v > 1.01:
        return None
    return round(v, 4)


def parse_stdout(text: str) -> dict:
    out = {}
    for line in (text or "").splitlines():
        m = LINE_RE.search(line)
        if not m:
            continue
        key = _canon(m.group("key"))
        if not key:
            continue
        try:
            v = float(m.group("val"))
        except ValueError:
            continue
        nv = _norm(v, bool(m.group("pct")))
        if nv is not None:
            out[key] = nv
    return out


def parse_json(payload) -> dict:
    out, flat = {}, {}

    def walk(d, prefix=""):
        if isinstance(d, dict):
            for k, v in d.items():
                walk(v, f"{prefix}{k}.")
        elif isinstance(d, (int, float)) and not isinstance(d, bool):
            flat[prefix.rstrip(".")] = float(d)

    walk(payload)
    for full, val in flat.items():
        key = _canon(full.rsplit(".", 1)[-1])
        if key:
            nv = _norm(val, False)
            if nv is not None:
                out.setdefault(key, nv)
    return out


def main() -> int:
    argv = sys.argv[1:]
    if "--" in argv:
        idx = argv.index("--")
        pre, cmd_args = argv[:idx], argv[idx + 1:]
    else:
        pre, cmd_args = argv, []

    api, project, file_arg = "http://localhost:8000", "", None
    i = 0
    while i < len(pre):
        if pre[i] == "--api":
            api = pre[i + 1]; i += 2
        elif pre[i] == "--project":
            project = pre[i + 1]; i += 2
        elif pre[i] == "--file":
            file_arg = pre[i + 1]; i += 2
        else:
            i += 1

    if not project:
        print("✗ --project pj_xxxxxxxx is required (project id from the ProjectIQ page URL).")
        return 2
    if not cmd_args and not file_arg:
        print("✗ Evaluation command missing. Add `-- python evaluate.py` (your script) at the end.")
        return 2

    stdout_text, command = "", ""
    if file_arg:
        path = Path(file_arg)
        if not path.exists():
            print(f"✗ File not found: {file_arg}")
            return 2
        text = path.read_text(errors="replace")
        try:
            metrics = parse_json(json.loads(text))
        except Exception:
            metrics = parse_stdout(text)
        command = f"parse {path.name}"
        print(f"• Parsed {path.name}")
    else:
        command = " ".join(shlex.quote(c) for c in cmd_args)
        print(f"• Running your evaluation: {command}")
        print("  (this may take a while — training is slow; timeout is 15 minutes)")
        try:
            proc = subprocess.run(cmd_args, capture_output=True, text=True, timeout=900)
        except FileNotFoundError as e:
            print(f"✗ Command not found: {e}. Activate your project venv first.")
            return 2
        except subprocess.TimeoutExpired:
            print("✗ Evaluation timed out after 15 minutes.")
            return 2
        stdout_text = (proc.stdout or "") + (proc.stderr or "")
        tail = "\n".join(stdout_text.strip().splitlines()[-8:])
        print("─" * 60 + f"\n{tail}\n" + "─" * 60)
        if proc.returncode != 0:
            print(f"⚠ Your command exited with code {proc.returncode} — still trying to parse any printed metrics.")

    metrics = parse_stdout(stdout_text) if stdout_text else {}
    if not file_arg:
        for name in RESULT_FILES:
            p = Path(name)
            if p.exists():
                try:
                    metrics = {**parse_json(json.loads(p.read_text(errors="replace"))), **metrics}
                    print(f"• Also read {name}")
                except Exception:
                    pass
                break

    if not metrics:
        print(
            "✗ No recognized metrics found.\n"
            "  Your script should print lines like:  accuracy: 0.91\n"
            "  (or write a metrics.json in the project folder), then re-run this."
        )
        return 1

    print(f"• Captured: {', '.join(f'{k}={v}' for k, v in sorted(metrics.items()))}")

    url = f"{api.rstrip('/')}/api/v1/projects/{project}/eval-results"
    payload = json.dumps({
        "metrics": metrics,
        "command": command,
        "stdout_excerpt": (stdout_text or "")[-1500:],
    }).encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = json.loads(e.read().decode()).get("detail", "")
        except Exception:
            pass
        print(f"✗ ProjectIQ rejected the results ({e.code}): {detail}")
        return 1
    except urllib.error.URLError as e:
        print(f"✗ Cannot reach ProjectIQ backend at {api} — is it running? ({e.reason})")
        return 1

    names = ", ".join(m["name"] for m in body.get("metrics", []))
    print(f"✓ Saved {body.get('count')} metric(s): {names}")
    print("  Open the project's Metrics page in ProjectIQ and refresh to see them")
    print('  — they will show the green "Measured" badge with full provenance.')
    return 0


if __name__ == "__main__":
    sys.exit(main())
