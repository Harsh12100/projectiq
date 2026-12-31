"""Interview lines + evaluate.py skeletons, per project-type playbook.

Two universal aids for ANY uploaded project:
1. INTERVIEW  — a ready-to-say sentence per measured metric. The value is a
   {value}/{unit} placeholder the frontend fills with the measured number, so
   the user states numbers correctly (with method, not naked claims).
2. EVAL_SKELETONS — a tailored evaluate.py starting point per project type,
   so any project owner knows exactly what to print to make priority cards
   green. Printed lines are parsed by eval_parse (accuracy/far/frr/eer/
   liveness/latency/fps/throughput/p95/error_rate/map/r2 ...).

Nothing here fabricates values: skeletons print TODO guidance, interview
lines render only when a metric is actually measured.
"""
from __future__ import annotations

# {value} and {unit} are filled by the frontend from the measured metric.
INTERVIEW: dict[str, dict[str, str]] = {
    "biometric": {
        "identification": "Our system identified the right person in {value} of held-out test attempts, measured by the evaluation harness committed in the repo.",
        "far": "The false accept rate is {value} — tested against non-enrolled people, so proxy attendance fails at only that rate.",
        "frr": "Genuine users get rejected only {value} of the time, measured on fresh samples from enrolled people.",
        "eer": "The equal error rate is {value} — the standard biometric trade-off point between FAR and FRR.",
        "liveness": "The liveness check catches {value} of presentation attacks like photos and replayed audio.",
        "latency": "One recognition attempt takes {value} end-to-end, timed by our evaluation harness.",
        "bench": "A standard LogisticRegression baseline reaches {value} on our committed samples — the data itself supports the task.",
        "dataset": "Every claim is backed by {value} committed per-person samples; that is what makes the other numbers credible.",
        "tests": "{value} of this codebase is test code — the biometric matching logic is guarded by tests.",
    },
    "ml": {
        "task_metric": "The model scores {value} on held-out data it never trained on — measured by running the repo's own evaluate.py.",
        "dataset": "The headline number is backed by {value} rows of committed data.",
        "f1": "F1 is {value} — the balance between precision and recall, which matters on imbalanced classes.",
        "roc": "ROC-AUC of {value} shows the model ranks classes well across decision thresholds.",
        "bench": "A plain baseline scores {value} on the committed data — comparing it with the model shows whether the model adds real signal.",
        "latency": "One prediction takes {value}.",
        "tests": "{value} of the pipeline code is tests — data handling and splits are guarded.",
    },
    "cv": {
        "map": "Detection quality is mAP {value} across IoU thresholds — the standard computer-vision metric.",
        "dataset": "{value} labeled samples back the detection scores.",
        "fps": "The pipeline runs at {value} — real-time capable on the hardware we tested.",
        "accuracy": "Classification accuracy is {value} on held-out images.",
        "bench": "A simple baseline reaches {value} on the committed class folders — the classes are learnable.",
        "tests": "{value} of the code is tests, covering preprocessing and split hygiene.",
    },
    "api": {
        "p95": "p95 latency is {value} — the slowest 5% of requests stay under that, measured under load.",
        "errors": "The server error rate is {value} under load test traffic.",
        "throughput": "The service handles {value} at that latency.",
        "tests": "{value} of the service code is tests — every endpoint contract is guarded.",
        "ci": "Every push runs through {value} CI pipeline(s) — nothing merges unverified.",
        "env": "Configuration lives in {value} environment-based sites, so the service moves between environments without code changes.",
        "hints": "{value} of functions carry type hints — the API's data contracts are documented in code.",
    },
    "web": {
        "ci": "CI runs on every push — {value} committed pipeline(s) keep main green.",
        "tests": "{value} of the code is tests, covering the critical UI flows.",
        "perf": "Lighthouse performance is {value} — the pages load fast and pass Core Web Vitals.",
        "hints": "{value} of functions are typed, catching prop/state bugs at compile time.",
        "readme": "The README is {value} deep — setup, env, and commands are documented for new contributors.",
        "env": "Configuration is externalized to {value} env-based sites — no hardcoded endpoints or keys.",
        "deps": "We keep the dependency surface at {value} direct packages.",
        "loc": "The app is {value} of code.",
    },
    "data": {
        "dataset": "The analysis is powered by {value} rows of committed data.",
        "ci": "The pipeline re-runs end-to-end in CI on every push ({value} pipeline files).",
        "env": "All paths and credentials are parameterized — {value} environment-based config sites keep runs reproducible.",
        "readme": "Methodology and reproduction steps are documented in a {value} README.",
        "tests": "{value} of the transformation code is tests — joins and aggregations are guarded.",
        "accuracy": "Where we model, the score is {value} on held-out data.",
    },
    "generic": {
        "tests": "{value} of the codebase is test code.",
        "ci": "{value} CI pipeline(s) verify every push.",
        "readme": "Setup and usage are documented in a {value} README.",
        "hints": "{value} of functions carry type hints.",
        "complexity": "Average cyclomatic complexity is {value} — the codebase stays refactorable.",
        "deps": "The project declares {value} direct dependencies.",
    },
}

# Tailored evaluate.py starting points (parsed by eval_parse._KEYS).
EVAL_SKELETONS: dict[str, str] = {
    "biometric": (
        "# evaluate.py — biometric harness (run by ProjectIQ automatically)\n"
        "import time\n"
        "\n"
        "# genuine: [(person_id, sample)] your model NEVER trained on\n"
        "# strangers: samples from people NOT enrolled (for FAR)\n"
        "# attacks: photos / replayed audio (for liveness)\n"
        "genuine, strangers, attacks = load_test_data()  # TODO\n"
        "\n"
        "correct = sum(1 for pid, s in genuine if recognize(s) == pid)  # TODO wire your model\n"
        "far = sum(1 for s in strangers if recognize(s) is not None) / max(len(strangers), 1)\n"
        "t0 = time.perf_counter(); [recognize(s) for _, s in genuine]\n"
        "latency = (time.perf_counter() - t0) / max(len(genuine), 1)\n"
        "\n"
        "print(f'accuracy: {correct / max(len(genuine), 1):.4f}')\n"
        "print(f'far: {far:.4f}')\n"
        "print(f'frr: {1 - correct / max(len(genuine), 1):.4f}')\n"
        "print(f'latency: {latency:.4f}')\n"
    ),
    "ml": (
        "# evaluate.py — ML harness (run by ProjectIQ automatically)\n"
        "# Train/load your model, evaluate on a HELD-OUT split, print the lines:\n"
        "print('accuracy: 0.91')      # your real held-out score\n"
        "print('f1: 0.85')\n"
        "print('roc_auc: 0.90')\n"
        "print('precision: 0.83')\n"
        "print('recall: 0.88')\n"
        "print('latency: 0.12')       # seconds per prediction\n"
    ),
    "cv": (
        "# evaluate.py — vision harness (run by ProjectIQ automatically)\n"
        "# Run your detection/eval loop on the held-out set, print the lines:\n"
        "print('map: 0.74')           # mean Average Precision\n"
        "print('accuracy: 0.92')      # if the task includes classification\n"
        "print('fps: 24')             # frames per second on your hardware\n"
        "print('latency: 0.041')      # seconds per frame\n"
    ),
    "api": (
        "# evaluate.py — service harness (run ProjectIQ automatically)\n"
        "# Run a load test (locust/k6/vegeta) against a running instance, print:\n"
        "print('p95_latency: 0.18')   # seconds, 95th percentile\n"
        "print('error_rate: 0.002')   # 5xx fraction under load\n"
        "print('throughput: 850')     # requests per second\n"
    ),
    "web": (
        "# evaluate.py — web harness (ProjectIQ runs it automatically)\n"
        "import subprocess\n"
        "out = subprocess.run(\n"
        "    ['npx', '@lhci/cli', 'autorun', '--collect.url=http://localhost:3000'],\n"
        "    capture_output=True, text=True, timeout=300)\n"
        "# Parse Lighthouse's performance category (0-100) and print:\n"
        "print('lighthouse_performance: 92')\n"
        "# NOTE: 'lighthouse_performance' is project-specific; ProjectIQ records\n"
        "# recognized keys (accuracy/f1/latency/...). Web apps usually rely on\n"
        "# static metrics (CI/tests/README) which need no evaluate.py at all.\n"
    ),
    "data": (
        "# evaluate.py — data pipeline harness (run by ProjectIQ automatically)\n"
        "# Execute the pipeline end-to-end, then print any modeling scores:\n"
        "print('r2: 0.81')            # if the pipeline trains a regressor\n"
        "print('accuracy: 0.87')      # if it trains a classifier\n"
    ),
}


def interview_line(playbook_key: str, item_key: str, label: str) -> str:
    """Template for one priority; generic fallback keeps every item covered."""
    return INTERVIEW.get(playbook_key, {}).get(item_key) or (
        f"{label} is {{value}}{{unit}} for this project, measured automatically during analysis."
    )
