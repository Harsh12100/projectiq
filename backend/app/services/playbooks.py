"""Project-type-aware metric playbooks.

Every project type has different numbers that matter most. A biometric
attendance app lives or dies by FAR/FRR (proxy fraud vs unfair rejection); a
web app by CI + tests; an API by latency; a generic ML repo by held-out task
metrics and dataset credibility. This module ranks metrics per detected
project type and explains WHAT each number is, WHY it matters, HOW MUCH it
matters, and HOW to improve it.

Honesty contract: a priority whose metric does not exist renders as
"not measured" with actionable guidance — values are never fabricated here.
"""
from __future__ import annotations

import re
from typing import Any, Optional

from .interview_lines import EVAL_SKELETONS, interview_line

# ---------------------------------------------------------------- matching

def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower().replace("_", " ")).strip()


def match_metric(aliases: list[str], metrics: list[Any]) -> Optional[Any]:
    """Exact (normalized) match against an alias list — never prefix matching,
    so 'Accuracy (benchmark)' can never masquerade as model accuracy."""
    by_name = {_norm(m.name): m for m in metrics}
    for a in aliases:
        m = by_name.get(_norm(a))
        if m is not None:
            return m
    return None


# ---------------------------------------------------------------- selection

_CATEGORY_PLAYBOOK = {
    "backend": "api",
    "frontend": "web",
    "fullstack": "web",
    "ml": "ml",
    "dl": "ml",
    "nlp": "ml",
    "genai": "ml",
    "data_science": "data",
    "data_engineering": "data",
    "cv": "cv",
}

_BIO_ROOTS = ("biometric", "attendance", "liveness", "fingerprint", "enroll", "spoof")  # documented; matching is root-substring based


def select_playbook(category: str, file_names: list[str], readme_text: str) -> str:
    """Pick the playbook. Biometric wins over the plain category when the repo
    itself shows face+voice (or explicit biometric) signals."""
    text = _norm(" ".join(file_names)) + " " + _norm(readme_text)

    def has(*roots: str) -> bool:
        return any(r in text for r in roots)

    face = has("face_recognition", "face-recognition", "facial", "deepface", "insightface", "face detect", "face_detect", "faceid", "face id", "/face", "face_")
    voice = has("voice", "speaker", "speech", "asr", "pyaudio", "audio_")
    # strong biometric words stand alone; moderate ones need a modality signal
    strong = has("biometric", "liveness", "fingerprint", "anti-spoof", "anti spoof")
    moderate = has("attendance", "enroll", "spoof")
    if (face and voice) or strong or ((face or voice) and moderate):
        return "biometric"
    return _CATEGORY_PLAYBOOK.get((category or "").lower(), "generic")


# ---------------------------------------------------------------- playbooks
# Every item: what (is it), why (does it matter), how_much (weight in plain
# words), improve (concrete next step that makes it measurable).

def _p(key, label, aliases, weight, what, why, how_much, improve):
    return {
        "key": key, "label": label, "aliases": aliases, "weight": weight,
        "what": what, "why": why, "how_much": how_much, "improve": improve,
    }


PLAYBOOKS: dict[str, dict[str, Any]] = {
    "biometric": {
        "key": "biometric",
        "title": "Biometric attendance (face + voice)",
        "headline": "Security-first: a wrong accept (proxy fraud) hurts far more than a wrong reject.",
        "priorities": [
            _p("identification", "Identification accuracy", [
                "identification accuracy", "identification accuracy (auto-eval)", "accuracy",
                "test accuracy", "accuracy (auto-eval)", "test accuracy (auto-eval)",
            ], "critical",
                "Of all test attempts by real enrolled people, how often the system picked the right person.",
                "This is the number users experience daily: every wrong ID is an attendance mistake.",
                "Make-or-break — the first number any reviewer asks for.",
                "Add an evaluate.py to the repo that loads your trained model, tests on held-out samples your model never trained on, and prints `accuracy: 0.93`. ProjectIQ runs it automatically on every analysis."),
            _p("far", "False Accept Rate (FAR)", [
                "far", "false accept rate", "far (auto-eval)", "false accept rate (auto-eval)", "false acceptance rate",
            ], "critical",
                "How often the system accepts someone who should be rejected — a stranger, a friend, or a photo.",
                "In attendance, a false accept is PROXY FRAUD: an absent student marked present. It attacks the product's whole reason to exist.",
                "Make-or-break — security products are judged by this number, near 0% is the goal.",
                "In evaluate.py, test samples from people who are NOT enrolled (and photo/replay attacks) and print `far: 0.02`. Every accept on a non-enrolled sample is one false accept."),
            _p("frr", "False Reject Rate (FRR)", [
                "frr", "false reject rate", "false rejection rate", "frr (auto-eval)",
            ], "high",
                "How often a genuine, enrolled person gets rejected.",
                "A false reject means a real student marked absent — unfair, and it erodes trust in the app.",
                "High — usually you tune it against FAR; too-strict systems reject real users.",
                "In evaluate.py, run enrolled users' fresh samples through recognition and print `frr: 0.05` (rejects ÷ attempts)."),
            _p("eer", "Equal Error Rate (EER)", [
                "eer", "equal error rate", "eer (auto-eval)",
            ], "high",
                "The operating point where FAR and FRR are equal — one number summarizing the security/fairness trade-off.",
                "Biometric papers and products standardize on EER; lower = better on both error types at once.",
                "High — quoting an EER signals you know the domain.",
                "Sweep your match threshold in evaluate.py, find where FAR == FRR, print `eer: 0.03`."),
            _p("liveness", "Liveness / anti-spoof catch rate", [
                "liveness", "liveness catch rate", "anti-spoofing rate", "spoof detection accuracy",
                "liveness (auto-eval)", "liveness catch rate (auto-eval)",
            ], "high",
                "How often presentation attacks (photos, screen replays, voice recordings) are caught.",
                "Face/voice systems' biggest attack is showing a photo or playing a recording.",
                "High — this is the anti-hack claim; 100% is impossible, honest numbers build trust.",
                "Collect attack samples (photos of enrolled users, played-back audio), run them through the detector, print `liveness: 0.90` (caught ÷ attacks)."),
            _p("latency", "Recognition latency", [
                "inference latency", "inference latency (p50)", "recognition latency", "latency", "latency (auto-eval)",
            ], "high",
                "Time from scan/speech to a decision, per attempt.",
                "Attendance queues are throughput-bound: 3s per student × 500 students = 25 minutes.",
                "High — under ~1s keeps real classrooms flowing.",
                "Time your model end-to-end in evaluate.py and print `latency: 0.42` (seconds) — or `latency_ms: 420`."),
            _p("bench", "Dataset benchmark (Accuracy / F1)", [
                "accuracy (benchmark)", "f1-score (benchmark)",
            ], "medium",
                "How separable your committed voice/face samples are under a standard baseline classifier (LogisticRegression, cross-validation).",
                "A high baseline says your data quality supports the task; a ~coin-flip value says collect more/better samples before tuning the model.",
                "Medium — it validates the DATA, not your model.",
                "Add more class folders / samples to your storage — the benchmark re-runs automatically on every analysis and grows more reliable as data grows."),
            _p("dataset", "Dataset size", [
                "dataset size", "dataset records",
            ], "medium",
                "How many labeled samples back every other number on this page.",
                "Numbers from 6 samples are fragile; numbers from 600 samples are defensible.",
                "Medium — it is the credibility multiplier for all claims above.",
                "Commit or connect more per-person samples (aim 10–20 per person across varied conditions)."),
            _p("tests", "Test-to-code ratio", [
                "test-to-code ratio",
            ], "medium",
                "Share of test code vs product code.",
                "Biometric logic (thresholds, matching) breaks silently; tests are the only guard.",
                "Medium — for a security product it protects every change you ship.",
                "Add pytest tests around matching/threshold logic; the ratio is re-measured automatically."),
        ],
    },
    "ml": {
        "key": "ml",
        "title": "ML / AI project",
        "headline": "Credibility first: held-out performance on real data, then the evidence that it is real.",
        "priorities": [
            _p("task_metric", "Accuracy / task metric (model)", [
                "accuracy", "test accuracy", "accuracy (auto-eval)", "test accuracy (auto-eval)",
                "accuracy (committed results)", "best cv score", "best cv score (auto-eval)", "mean cv score",
            ], "critical",
                "Your model's score on data it did NOT train on — the actual performance claim.",
                "Everything else is decoration; this is the number that says the model works.",
                "Make-or-break — the headline number of the project.",
                "Add an evaluate.py that trains/loads the model, evaluates on a held-out split, and prints `accuracy: 0.91`. ProjectIQ executes it automatically each analysis."),
            _p("dataset", "Dataset size", [
                "dataset size", "dataset records",
            ], "critical",
                "Rows/samples behind the headline number.",
                "91% on 50 rows is luck; 91% on 50,000 rows is a result. Reviewers always ask.",
                "Make-or-break — without dataset size the accuracy claim cannot be judged.",
                "Commit the dataset (CSV/Parquet) or document row counts; ProjectIQ counts rows automatically from committed files."),
            _p("f1", "F1 / Precision / Recall", [
                "f1", "f1-score", "f1 (auto-eval)", "f1-score (auto-eval)", "precision", "recall",
                "precision / recall / f1", "precision (auto-eval)", "recall (auto-eval)",
            ], "high",
                "Error balance: precision (when it says positive, how often right) and recall (of all positives, how many found).",
                "On imbalanced data accuracy lies; F1/PR tell the truth about the minority class.",
                "High — mandatory when classes are imbalanced or errors are costly.",
                "Print `f1: 0.85`, `precision: 0.83`, `recall: 0.88` from evaluate.py."),
            _p("roc", "ROC-AUC", [
                "roc-auc", "roc auc", "auc", "roc-auc (auto-eval)", "roc-auc (mean)",
            ], "medium",
                "Ranking quality across all thresholds, independent of any single cutoff.",
                "Shows the model separates classes even when you move the decision threshold.",
                "Medium — most valuable for threshold-tunable systems.",
                "Print `roc_auc: 0.90` from evaluate.py using predict_proba scores."),
            _p("bench", "Dataset benchmark (Accuracy / F1)", [
                "accuracy (benchmark)", "f1-score (benchmark)",
            ], "medium",
                "Baseline classifier score on your committed dataset.",
                "Separates 'model is weak' from 'data is weak' — if a simple baseline matches your model, the model adds nothing.",
                "Medium — a diagnostic, not a headline.",
                "Commit labeled data folders/CSVs; the auto-benchmark runs on every analysis."),
            _p("latency", "Inference latency", [
                "inference latency", "inference latency (p50)", "latency", "latency (auto-eval)",
            ], "medium",
                "Time for one prediction in production conditions.",
                "A accurate model that takes 5s per call may be unusable.",
                "Medium — becomes critical in real-time products.",
                "Time model.predict() in evaluate.py and print `latency: 0.12`."),
            _p("tests", "Test-to-code ratio", [
                "test-to-code ratio",
            ], "medium",
                "Share of test code vs pipeline code.",
                "Silent data bugs (skewed splits, leaks) are the ML killer; tests catch the mechanics.",
                "Medium — protects every future change.",
                "Add tests for data loading, split logic, and metric computation."),
        ],
    },
    "cv": {
        "key": "cv",
        "title": "Computer vision project",
        "headline": "Detection quality (mAP) and real-time speed (FPS) lead; dataset credibility backs them.",
        "priorities": [
            _p("map", "mAP (mean Average Precision)", [
                "map", "map@0.5", "map 0.5", "mean average precision", "map (auto-eval)",
            ], "critical",
                "Standard detection/localization quality across IoU thresholds.",
                "Accuracy alone hides localization failures; mAP is the domain's contract.",
                "Make-or-break — reviewers expect mAP for any detection claim.",
                "Print `map: 0.74` from your eval loop (or `mAP@0.5: 0.81`)."),
            _p("dataset", "Dataset size", [
                "dataset size", "dataset records",
            ], "critical",
                "Number of labeled images/boxes behind the score.",
                "Vision scores swing wildly with data volume and diversity.",
                "Make-or-break — small sets overfit silently.",
                "Commit dataset stats or a data card; ProjectIQ counts committed rows/files automatically."),
            _p("fps", "FPS / latency", [
                "fps", "frames per second", "inference latency", "inference latency (p50)", "latency",
                "fps (auto-eval)", "frames per second (auto-eval)",
            ], "high",
                "Frames processed per second (or ms per frame).",
                "Real-time vision lives at ≥15–30 FPS; otherwise the product is offline-only.",
                "High — decides where the model can run (edge vs server).",
                "Time the per-frame loop and print `fps: 24` or `latency: 0.041`."),
            _p("accuracy", "Accuracy", [
                "accuracy", "test accuracy", "accuracy (auto-eval)",
            ], "high",
                "Plain classification accuracy on held-out images.",
                "Complementary to mAP when the task includes recognition/classification.",
                "High for classifiers, lower priority for pure detectors.",
                "Print `accuracy: 0.92` from evaluate.py."),
            _p("bench", "Dataset benchmark", [
                "accuracy (benchmark)",
            ], "medium",
                "Baseline separability of committed image class folders.",
                "Quick check that classes are learnable before deep tuning.",
                "Medium — data sanity check.",
                "Upload/commit class folders (one folder per class); auto-benchmark handles the rest."),
            _p("tests", "Test-to-code ratio", [
                "test-to-code ratio",
            ], "medium",
                "Test code share.",
                "Preprocessing bugs (augmentation on val set!) are common and silent.",
                "Medium.",
                "Add tests for transforms and split hygiene."),
        ],
    },
    "api": {
        "key": "api",
        "title": "API / backend service",
        "headline": "Reliability under load: latency and error rate first, then the tests that protect them.",
        "priorities": [
            _p("p95", "p95 latency", [
                "p95 latency", "latency p95", "p95", "inference latency", "inference latency (p50)", "latency",
                "p95 latency (auto-eval)",
            ], "critical",
                "Response time the slowest 5% of users experience.",
                "Averages hide pain; p95 is where users churn.",
                "Make-or-break — the standard SLO unit for services.",
                "Add a load test (locust/k6) and print `p95_latency: 0.18`. ProjectIQ ingests values printed by evaluate.py."),
            _p("errors", "Error rate (5xx)", [
                "error rate", "5xx rate", "error rate (auto-eval)", "error_rate",
            ], "critical",
                "Fraction of requests that fail server-side.",
                "Reliability is the product for an API; 1% errors = 1M failed calls at scale.",
                "Make-or-break — target <0.1% for production services.",
                "Run the load test, print `error_rate: 0.002`."),
            _p("throughput", "Throughput (RPS)", [
                "throughput", "requests per second", "rps", "requests/sec",
                "throughput (auto-eval)", "requests per second (auto-eval)", "rps (auto-eval)",
            ], "high",
                "Requests handled per second at acceptable latency.",
                "Capacity planning: knowing your ceiling prevents outage-by-virality.",
                "High — pair it with p95 to describe the performance envelope.",
                "Print `throughput: 850` (RPS) from the same load test."),
            _p("tests", "Test-to-code ratio", [
                "test-to-code ratio",
            ], "high",
                "Test code share.",
                "APIs are contract surfaces; regressions ship directly to every client.",
                "High — the main regression guard for services.",
                "Add pytest tests per endpoint (auth, validation, error paths); measured automatically."),
            _p("ci", "CI/CD pipeline", [
                "ci/cd pipeline files", "ci/cd pipeline",
            ], "high",
                "Automated build/test/deploy pipelines committed in the repo.",
                "Every merge gets verified on a clean machine — the service stays deployable.",
                "High — 0 pipelines means every deploy is a leap of faith.",
                "Add .github/workflows/ci.yml running your test suite; re-run analysis to record it."),
            _p("env", "Environment-based configuration", [
                "environment-based configuration",
            ], "medium",
                "Config read from environment variables rather than hardcoded values.",
                "Services move between dev/staging/prod; hardcoded config breaks portability and leaks secrets.",
                "Medium — a deployability fact.",
                "Route settings through os.environ/pydantic-settings; ProjectIQ counts config sites automatically."),
            _p("hints", "Type-hint coverage", [
                "type-hint coverage",
            ], "medium",
                "Share of functions with annotated signatures.",
                "Types are executable documentation for the API's data contracts.",
                "Medium — pays off as the team/codebase grows.",
                "Annotate function signatures; coverage is re-measured on every analysis."),
        ],
    },
    "web": {
        "key": "web",
        "title": "Web / frontend app",
        "headline": "Shipping safety: CI + tests lead; docs and dependency hygiene follow.",
        "priorities": [
            _p("ci", "CI/CD pipeline", [
                "ci/cd pipeline files", "ci/cd pipeline",
            ], "high",
                "Automated build+test+deploy on every push.",
                "For web apps, a broken main branch blocks the whole team; CI is the safety net.",
                "High — the first thing senior reviewers check.",
                "Add .github/workflows/ci.yml (install, lint, build, test); re-run analysis."),
            _p("tests", "Test-to-code ratio", [
                "test-to-code ratio",
            ], "high",
                "Test code vs product code.",
                "UI regressions reach users instantly; component tests catch them pre-deploy.",
                "High — even a small suite on critical flows moves the number honestly.",
                "Add component/E2E tests (vitest/playwright); measured automatically."),
            _p("perf", "Performance score (Lighthouse)", [
                "lighthouse performance", "performance score", "lighthouse",
            ], "high",
                "Google Lighthouse 0–100 for loading speed and runtime health.",
                "Users abandon slow pages; Core Web Vitals affect SEO.",
                "High — the standard web performance unit.",
                "Run Lighthouse CI (`npx @lhci/cli autorun`) and print `lighthouse_performance: 92` — or commit the report; ProjectIQ can ingest it via evaluate.py."),
            _p("hints", "TypeScript / type coverage", [
                "type-hint coverage",
            ], "medium",
                "Share of typed functions/modules.",
                "Types catch prop/state bugs at compile time instead of production.",
                "Medium — strongly recommended as the app grows.",
                "Migrate core modules to TS or add annotations; measured automatically."),
            _p("readme", "README depth", [
                "readme documentation depth",
            ], "medium",
                "Documentation completeness (setup, env, commands).",
                "The first file every teammate/user reads; thin docs block adoption.",
                "Medium.",
                "Expand README (setup, env vars, scripts, screenshots); re-measured on each analysis."),
            _p("env", "Environment-based configuration", [
                "environment-based configuration",
            ], "medium",
                "Config via env vars (API URLs, keys).",
                "Hardcoded endpoints/keys break across environments and leak secrets.",
                "Medium.",
                "Move config to .env* + expose through a typed config module."),
            _p("deps", "Declared dependencies", [
                "declared dependencies",
            ], "low",
                "Count of direct packages in the manifest.",
                "Every dependency is a supply-chain risk and a bundle-size cost.",
                "Low — informational; trends matter more than the absolute number.",
                "Audit package.json; remove unused deps."),
            _p("loc", "Lines of code", [
                "lines of code",
            ], "low",
                "Codebase size.",
                "Context for every other number, and honest scope evidence.",
                "Low — descriptive.",
                "Nothing to improve — it is a fact, not a goal."),
        ],
    },
    "data": {
        "key": "data",
        "title": "Data science / pipeline",
        "headline": "Reproducibility and dataset credibility lead; pipeline tests protect the rest.",
        "priorities": [
            _p("dataset", "Dataset size", [
                "dataset size", "dataset records",
            ], "critical",
                "Rows/columns of the data behind your findings.",
                "Conclusions are only as strong as the data behind them.",
                "Make-or-break.",
                "Commit data (or a data card with row counts); ProjectIQ counts committed files automatically."),
            _p("ci", "CI/CD pipeline", [
                "ci/cd pipeline files", "ci/cd pipeline",
            ], "high",
                "Automated pipeline execution on push.",
                "Data code rots fast; CI re-proves the pipeline still runs.",
                "High — the reproducibility backbone.",
                "Add .github/workflows/ci.yml executing the pipeline end-to-end on sample data."),
            _p("env", "Environment-based configuration", [
                "environment-based configuration",
            ], "high",
                "Env-var configuration sites.",
                "Hardcoded paths/credentials kill reproducibility on any other machine.",
                "High — env config is what makes runs reproducible.",
                "Parameterize paths/keys via os.environ; measured automatically."),
            _p("readme", "README depth", [
                "readme documentation depth",
            ], "high",
                "Documentation of methodology, sources, and usage.",
                "For data work the write-up IS the deliverable for reviewers.",
                "High.",
                "Document data dictionary, methodology, and reproduction steps in README."),
            _p("tests", "Test-to-code ratio", [
                "test-to-code ratio",
            ], "medium",
                "Test share.",
                "Transformation bugs (dropped rows, wrong joins) are silent and expensive.",
                "Medium.",
                "Test loaders, joins, and aggregations with pytest."),
            _p("accuracy", "Model / analysis score", [
                "accuracy", "accuracy (auto-eval)", "accuracy (benchmark)", "r2", "r2 score",
            ], "medium",
                "Predictive score if the project trains models.",
                "Turns 'we explored' into 'we achieved'.",
                "Medium — only relevant when modeling exists.",
                "Print `accuracy: 0.87` or `r2: 0.81` from evaluate.py."),
        ],
    },
    "generic": {
        "key": "generic",
        "title": "General engineering",
        "headline": "Engineering fundamentals: tests, CI, docs — the portable quality signals.",
        "priorities": [
            _p("tests", "Test-to-code ratio", [
                "test-to-code ratio",
            ], "high",
                "Share of test code vs product code.",
                "Tests are the single best predictor of safe change.",
                "High.",
                "Add a test suite (pytest/vitest); the ratio updates automatically."),
            _p("ci", "CI/CD pipeline", [
                "ci/cd pipeline files", "ci/cd pipeline",
            ], "high",
                "Automated verification on every push.",
                "Keeps main green and deploys boring.",
                "High.",
                "Add a GitHub Actions workflow; re-run analysis."),
            _p("readme", "README depth", [
                "readme documentation depth",
            ], "high",
                "Setup + usage documentation.",
                "First contact for every reviewer and teammate.",
                "High.",
                "Cover setup, env, commands, examples in README."),
            _p("hints", "Type-hint coverage", [
                "type-hint coverage",
            ], "medium",
                "Annotated function share.",
                "Types are documentation that cannot go stale.",
                "Medium.",
                "Annotate signatures; measured automatically."),
            _p("complexity", "Average cyclomatic complexity", [
                "average cyclomatic complexity",
            ], "medium",
                "Average branching complexity per function.",
                "High complexity correlates with bugs; <10 is the classic guard.",
                "Medium — lower is better.",
                "Refactor hot functions into smaller units; re-measured on analysis."),
            _p("deps", "Declared dependencies", [
                "declared dependencies",
            ], "low",
                "Direct dependency count.",
                "Supply-chain surface area.",
                "Low.",
                "Prune unused packages."),
        ],
    },
}


# ---------------------------------------------------------------- building

def build_priority(analysis: Any, metrics: list[Any]) -> dict[str, Any]:
    """Rank + explain the numbers that matter for THIS project. Unmatched
    priorities come back as honest not_measured items with guidance."""
    key = getattr(analysis, "playbook_key", None)
    if not key or key not in PLAYBOOKS:
        key = select_playbook(
            str(getattr(analysis, "detected_category", "") or ""),
            [], "",
        )
    pb = PLAYBOOKS[key]
    items: list[dict[str, Any]] = []
    for spec in pb["priorities"]:
        m = match_metric(spec["aliases"], metrics)
        item = {k: spec[k] for k in ("key", "label", "weight", "what", "why", "how_much", "improve")}
        item["interview"] = interview_line(pb["key"], spec["key"], spec["label"])
        if m is not None and (getattr(m, "value", None) is not None or getattr(m, "value_text", None)):
            item.update(
                status="measured",
                value=m.value,
                value_text=m.value_text,
                unit=m.unit,
                metric_name=m.name,
                verification=str(getattr(m, "verification_status", "not_measured")).split(".")[-1],
            )
        else:
            item.update(status="not_measured", value=None, value_text=None,
                        unit=None, metric_name=None, verification="not_measured")
        items.append(item)
    measured = sum(1 for i in items if i["status"] == "measured")
    return {
        "playbook": {
            "key": pb["key"], "title": pb["title"], "headline": pb["headline"],
            "eval_skeleton": EVAL_SKELETONS.get(pb["key"]),
        },
        "items": items,
        "measured_count": measured,
        "total": len(items),
    }
