"""Universal detection engine: languages, frameworks, libraries, databases,
testing frameworks, project structure, and the 12 supported categories.

Detection is purely static (imports + dependency manifests + structure).
Confidence-weighted scoring picks ONE category; ties break by specificity.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any

from .base import AnalysisContext

LANG_BY_EXT = {
    ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript",
    ".tsx": "TypeScript", ".r": "R", ".java": "Java", ".kt": "Kotlin", ".swift": "Swift",
    ".go": "Go", ".rb": "Ruby", ".php": "PHP", ".c": "C", ".cpp": "C++", ".cs": "C#",
    ".dart": "Dart", ".ipynb": "Jupyter Notebook", ".sql": "SQL", ".scala": "Scala",
    ".html": "HTML", ".css": "CSS", ".vue": "Vue", ".sh": "Shell",
}

# category -> weighted signals
FRAMEWORK_TO_CATEGORY: dict[str, tuple[str, float]] = {
    "sklearn": ("ml", 3), "scikit-learn": ("ml", 3), "xgboost": ("ml", 3),
    "lightgbm": ("ml", 3), "catboost": ("ml", 3),
    "torch": ("dl", 3), "pytorch": ("dl", 3), "tensorflow": ("dl", 3), "keras": ("dl", 3),
    "transformers": ("dl", 2), "jax": ("dl", 2),
    "langchain": ("genai", 3), "llama-index": ("genai", 3), "llama_index": ("genai", 3),
    "chromadb": ("genai", 3), "pinecone": ("genai", 3), "qdrant": ("genai", 3),
    "weaviate": ("genai", 3), "pgvector": ("genai", 2), "openai": ("genai", 1),
    "nltk": ("nlp", 3), "spacy": ("nlp", 3), "gensim": ("nlp", 3), "rouge-score": ("nlp", 2),
    "sacrebleu": ("nlp", 3), "datasets": ("ml", 1),
    "opencv": ("cv", 3), "cv2": ("cv", 3), "torchvision": ("cv", 2),
    "ultralytics": ("cv", 3), "yolo": ("cv", 3), "pillow": ("cv", 1), "PIL": ("cv", 1),
    "pyspark": ("data_engineering", 3), "airflow": ("data_engineering", 3),
    "dbt": ("data_engineering", 3), "dlt": ("data_engineering", 2), "kafka": ("data_engineering", 2),
    "great_expectations": ("data_engineering", 2), "prefect": ("data_engineering", 2),
    "dagster": ("data_engineering", 2),
    "fastapi": ("backend", 3), "flask": ("backend", 3), "django": ("backend", 3),
    "express": ("backend", 3), "spring": ("backend", 3), "gin": ("backend", 3),
    "fastify": ("backend", 3), "celery": ("backend", 1),
    "next": ("fullstack", 3), "nextjs": ("fullstack", 3), "nuxt": ("fullstack", 3),
    "react": ("frontend", 3), "vue": ("frontend", 3), "svelte": ("frontend", 3),
    "angular": ("frontend", 3), "vite": ("frontend", 2), "tailwindcss": ("frontend", 1),
    "react-native": ("mobile", 3), "flutter": ("mobile", 3), "@ionic": ("mobile", 2),
}

PY_IMPORT_TO_CATEGORY = dict(FRAMEWORK_TO_CATEGORY)

# libraries that co-exist with data science without ML
DS_LIBS = {"pandas", "numpy", "matplotlib", "seaborn", "plotly", "polars", "scipy", "statsmodels"}

DB_KEYWORDS = ["postgresql", "postgres", "mysql", "sqlite", "mongodb", "redis", "supabase",
               "firebase", "dynamodb", "cassandra", "elasticsearch", "prisma", "sqlalchemy",
               "pgvector", "neo4j", "clickhouse"]

TEST_FILE_PATTERNS = re.compile(r"(^|/)(test_[^/]+\.py|[^/]+_test\.(py|js|ts|go)|[^/]+\.test\.(js|jsx|ts|tsx)|[^/]+\.spec\.(js|jsx|ts|tsx))$")
TEST_DIRS = ("tests/", "test/", "__tests__/", "spec/")


def detect_languages(ctx: AnalysisContext) -> dict[str, Any]:
    counts = Counter(LANG_BY_EXT.get(f.ext) for f in ctx.files if LANG_BY_EXT.get(f.ext))
    return {"languages": [l for l, _ in counts.most_common(8)], "file_counts": dict(counts.most_common(8))}


def _dependency_file_hints(ctx: AnalysisContext) -> list[str]:
    """Extract library names from requirements.txt / pyproject.toml / package.json."""
    hints: list[str] = []
    for f in ctx.files:
        base = f.path.rsplit("/", 1)[-1].lower()
        if base == "requirements.txt":
            for line in f.content.splitlines():
                line = line.strip()
                if line and not line.startswith(("#", "-")):
                    pkg = re.split(r"[<>=~\[;]", line)[0].strip().lower()
                    if pkg:
                        hints.append(pkg)
        elif base == "pyproject.toml":
            for m in re.finditer(r"^\s*\"?([A-Za-z0-9_\-\.]+)\"?\s*=", f.content, re.M):
                hints.append(m.group(1).lower())
            for m in re.finditer(r"(?:dependencies|requires)\s*=\s*\[(.*?)\]", f.content, re.S):
                for pkg in re.findall(r"\"([A-Za-z0-9_\-\.\[\]=<>~]+)\"", m.group(1)):
                    hints.append(pkg.split("[")[0].lower())
        elif base == "package.json":
            try:
                data = json.loads(f.content)
                for section in ("dependencies", "devDependencies"):
                    hints.extend((data.get(section) or {}).keys())
            except json.JSONDecodeError:
                pass
        elif base == "pubspec.yaml":
            hints.append("flutter")
    return [h for h in hints if h]


def detect_frameworks(ctx: AnalysisContext) -> dict[str, Any]:
    hints = _dependency_file_hints(ctx)
    hint_set = {h.lower() for h in hints}

    # imports from python files
    imports: set[str] = set()
    for f in ctx.files:
        if f.ext == ".py":
            for m in re.finditer(r"^\s*(?:from|import)\s+([A-Za-z0-9_\.]+)", f.content, re.M):
                imports.add(m.group(1).split(".")[0].lower())

    found: set[str] = set()
    for name in FRAMEWORK_TO_CATEGORY:
        probe = name.lower().replace("-", "_")
        if probe in hint_set or probe in imports or name.lower() in {h.replace("_", "-") for h in hint_set}:
            found.add(name)

    # JS frameworks live in package.json hints
    for pkg in hint_set:
        if pkg in {k.lower() for k in FRAMEWORK_TO_CATEGORY}:
            found.add(pkg if pkg in FRAMEWORK_TO_CATEGORY else pkg)

    display = sorted(found)
    # prettier display names
    display_map = {
        "sklearn": "scikit-learn", "next": "Next.js", "react": "React", "vue": "Vue",
        "svelte": "Svelte", "angular": "Angular", "tailwindcss": "Tailwind CSS",
        "fastapi": "FastAPI", "flask": "Flask", "django": "Django", "express": "Express",
        "opencv": "OpenCV", "torch": "PyTorch", "tensorflow": "TensorFlow", "keras": "Keras",
        "transformers": "Hugging Face Transformers", "langchain": "LangChain",
        "llama_index": "LlamaIndex", "nltk": "NLTK", "spacy": "spaCy", "pandas": "pandas",
        "numpy": "NumPy", "opencv2": "OpenCV",
    }
    frameworks = list(dict.fromkeys(display_map.get(x, x) for x in display))
    return {"frameworks": frameworks[:12], "hints": sorted(hint_set)[:40], "imports": sorted(imports)[:60]}


def detect_databases(ctx: AnalysisContext) -> list[str]:
    text = "\n".join(f.content[:2000] for f in ctx.files if f.ext in (".py", ".ts", ".js", ".env", ".yaml", ".yml", ".toml", ".json", ".txt"))
    found = []
    for kw in DB_KEYWORDS:
        if re.search(rf"(?i)\b{re.escape(kw)}\b", text):
            found.append(kw)
    return found[:8]


def detect_test_files(ctx: AnalysisContext) -> dict[str, Any]:
    test_files = [f.path for f in ctx.files if TEST_FILE_PATTERNS.search(f.path) or f.path.startswith(TEST_DIRS)]
    has_pytest = any(f.path.endswith(("pytest.ini", "pyproject.toml", "setup.cfg")) and "pytest" in f.content.lower() for f in ctx.files)
    has_jest = any(f.path.endswith("package.json") and re.search(r"(jest|vitest)", f.content) for f in ctx.files)
    return {"test_files": test_files, "count": len(test_files), "runner": "pytest" if has_pytest else ("jest/vitest" if has_jest else None)}


def detect_entry_points(ctx: AnalysisContext) -> list[str]:
    entry: list[str] = []
    for f in ctx.files:
        base = f.path.rsplit("/", 1)[-1]
        if base in ("main.py", "app.py", "manage.py", "train.py", "run.py", "server.py", "index.js", "index.ts", "main.ts", "main.go"):
            entry.append(f.path)
        if f.path.endswith(("package.json",)) and '"main"' in f.content:
            entry.append(f.path)
    return entry[:10]


def detect_category(ctx: AnalysisContext) -> dict[str, Any]:
    """Score the 12 categories; return {category, confidence, scores}."""
    scores: Counter[str] = Counter()
    hints = set(ctx.detected.get("framework_hints", []))
    imports = set(ctx.detected.get("python_imports", []))
    langs = [l.lower() for l in ctx.detected.get("languages", [])]

    # dependency + import signals
    for lib in list(hints) + list(imports):
        norm = lib.lower().replace("-", "_")
        for key, (cat, weight) in FRAMEWORK_TO_CATEGORY.items():
            if norm == key.lower().replace("-", "_"):
                scores[cat] += weight
                break

    # content keyword signals (bounded scan)
    text = "\n".join(f.content[:1500] for f in ctx.files[:120]).lower()
    keyword_signals = {
        "genai": [(r"\brag\b", 2), (r"vector\s*(store|db|search|index)", 2), (r"retrieval.augmented", 3), (r"embedding", 1)],
        "ml": [(r"train_test_split", 2), (r"cross[_ ]val", 2), (r"randomforest|gradientboost|xgboost", 2), (r"\.fit\(", 1)],
        "dl": [(r"\.cuda\(\)|to\s*\(\s*[\"']cuda", 2), (r"nn\.module", 2), (r"epoch", 1)],
        "nlp": [(r"\bbleu\b|\brouge\b|perplexity|tokeniz", 2)],
        "cv": [(r"imread|bounding box|mAP|object detection|image classification", 2)],
        "backend": [(r"@app\.(get|post|route)|router\.(get|post)|app\.listen|Blueprint", 2)],
        "frontend": [(r"useState|useEffect|<template>|componentdidmount", 2)],
        "data_engineering": [(r"pipeline\s*\(|etl|data\.factory|warehouse", 1)],
        "mobile": [(r"uikit|swiftui|composable|androidx|widgetbuild", 2)],
    }
    for cat, patterns in keyword_signals.items():
        for pattern, weight in patterns:
            if re.search(pattern, text):
                scores[cat] += weight

    # structural signals
    notebook_heavy = sum(1 for p in ctx.paths if p.endswith(".ipynb"))
    if notebook_heavy and not scores["ml"] and not scores["dl"] and not scores["genai"]:
        scores["data_science"] += 2
    if DS_LIBS & hints and not scores["ml"] and not scores["dl"] and not scores["genai"] and not scores["nlp"] and not scores["cv"]:
        scores["data_science"] += 2
    if "typescript" in langs and ("react" in hints or "vue" in hints or "svelte" in hints) and scores["backend"]:
        scores["fullstack"] += 3
    if ("next" in hints or "nextjs" in hints or "nuxt" in hints) :
        scores["fullstack"] += 2
    if ("react-native" in hints or "flutter" in hints or "swift" in langs or "kotlin" in langs or "dart" in langs):
        scores["mobile"] += 3
    if scores["backend"] and not any(scores[c] for c in ("ml", "dl", "genai", "nlp", "cv", "data_engineering", "data_science")):
        scores["backend"] += 1
    if scores["frontend"] and not scores["backend"] and not scores["fullstack"] and not scores["mobile"]:
        scores["frontend"] += 1

    if not scores:
        scores["other"] = 1

    top_cat, top_score = scores.most_common(1)[0]
    total = sum(scores.values())
    confidence = round(top_score / total, 2) if total else 0.0
    return {
        "category": top_cat,
        "confidence": confidence,
        "scores": dict(scores.most_common()),
    }


def run_detection(ctx: AnalysisContext) -> None:
    """Populate ctx.detected with all detection layers."""
    ctx.detected.update(detect_languages(ctx))
    fw = detect_frameworks(ctx)
    ctx.detected["framework_hints"] = fw["hints"]
    ctx.detected["python_imports"] = fw["imports"]
    ctx.detected["frameworks"] = fw["frameworks"]
    ctx.detected["databases"] = detect_databases(ctx)
    ctx.detected["tests"] = detect_test_files(ctx)
    ctx.detected["entry_points"] = detect_entry_points(ctx)
    cat = detect_category(ctx)
    ctx.detected["detected_category"] = cat["category"]
    ctx.detected["category_confidence"] = cat["confidence"]
    ctx.detected["category_scores"] = cat["scores"]
