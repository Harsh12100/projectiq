"""Auto-benchmark: zero-user-step measurement for repos that commit data.

The "repo do, numbers lo" engine, part 2 — no evaluate.py required:

1. Repo commits a trained model artifact (.pkl/.joblib/.sav) + a labeled
   dataset  -> the artifact is loaded and evaluated on that dataset.
   Metrics: "<Label> (model artifact)" — the project's own model, really run.
2. Repo commits only a dataset                            -> ProjectIQ trains a
   standard LogisticRegression baseline (3-fold CV, numeric features, capped
   rows) on it. Metrics: "<Label> (benchmark)" — clearly labeled as a
   DATASET benchmark, NOT the project's own model. Resume bullets can say
   "achieved X on a standard baseline benchmark", never "our model scored X".

Honesty: everything measured here really ran on this machine, in-process,
with row/time caps; methodology text always states exactly what was measured.
Nothing found/failed -> nothing recorded, at most one actionable
recommendation. Values are never fabricated.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ..models.schemas import Metric, VerificationStatus
from .store import get_store

DATASET_EXTS = {".csv", ".parquet", ".feather"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp"}
AUDIO_EXTS = {".wav", ".wave", ".m4a", ".mp3", ".flac", ".ogg"}
ARTIFACT_EXTS = {".pkl", ".joblib", ".sav"}
MAX_DATASET_BYTES = 100 * 1024 * 1024      # 100 MB per file
MAX_ROWS = 20_000
MAX_MEDIA_FILES_PER_CLASS = 60
MIN_PER_CLASS = 3
TARGET_NAMES = {"target", "label", "class", "y", "outcome", "diagnosis", "species", "churn", "survived", "price", "medv"}

# folder names that hold media but are NOT class labels
_NON_CLASS_DIRS = {
    "data", "dataset", "datasets", "images", "image", "img", "audio", "audio_samples",
    "samples", "sample", "clips", "wav", "files", "media", "assets", "static", "public",
    "icons", "logo", "logos", "test", "tests", "screenshots", "uploads", "tmp", "eval_data",
    # evaluation harness trees: the project's own evaluate.py consumes these;
    # they are not dataset-benchmark classes (repo-committed test_data included)
    "test_data", "genuine", "strangers", "proxy_test",
}

# filename prefixes that are generic containers, not class labels
_NON_CLASS_PREFIXES = {
    "screenshot", "img", "icon", "logo", "audio", "clip", "voice", "sample", "recording",
    "test", "file", "image", "wav", "media", "asset", "temp", "photo", "pic",
}


def _prefix_class(name: str) -> str | None:
    """Infer a class label from a filename prefix: harsh_c1.wav -> 'harsh'.

    Accepts 'name_separated' and 'name-dashed' stems; the head must look like
    a label (>=3 chars, has a letter). Generic prefixes (img_, screenshot_)
    return None — they are containers, not classes.
    """
    stem = name.rsplit(".", 1)[0]
    for sep in ("_", "-"):
        if sep in stem:
            head = stem.split(sep, 1)[0].strip().lower()
            if len(head) >= 3 and any(c.isalpha() for c in head) and not head.isdigit() \
                    and head not in _NON_CLASS_DIRS and head not in _NON_CLASS_PREFIXES:
                return head
    return None

_SUFFIX_ART = " (model artifact)"
_SUFFIX_BM = " (benchmark)"

_LABELS = [
    ("accuracy", "Accuracy"),
    ("precision", "Precision"),
    ("recall", "Recall"),
    ("f1", "F1-score"),
    ("roc_auc", "ROC-AUC"),
]


def _find_datasets(root: Path) -> list[Path]:
    files = [p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in DATASET_EXTS
             and p.stat().st_size <= MAX_DATASET_BYTES]
    files.sort(key=lambda p: p.stat().st_size, reverse=True)
    return files[:3]


def _find_artifact(root: Path) -> Path | None:
    cands = [p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in ARTIFACT_EXTS
             and p.stat().st_size <= 300 * 1024 * 1024]
    cands.sort(key=lambda p: p.stat().st_size, reverse=True)
    return cands[0] if cands else None


def _pick_target(df, model=None) -> str | None:
    cols = [c.lower() for c in df.columns]
    for name in TARGET_NAMES:
        for i, c in enumerate(cols):
            if c == name or c.endswith(f"_{name}"):
                return df.columns[i]
    if model is not None:
        n = getattr(model, "n_features_in_", None)
        if n is not None and len(df.columns) == n + 1:
            return df.columns[-1]
    return df.columns[-1] if len(df.columns) >= 2 else None


def _load_dataset(path: Path):
    import pandas as pd

    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, nrows=MAX_ROWS)
    if path.suffix.lower() == ".parquet":
        return pd.read_parquet(path)[:MAX_ROWS]
    return pd.read_feather(path)[:MAX_ROWS]


def _eval_artifact(artifact: Path, df, target_col: str) -> dict[str, float] | None:
    """Load the committed model and really evaluate it on the dataset."""
    import joblib
    import numpy as np
    import pandas as pd
    from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score

    try:
        model = joblib.load(artifact)
    except Exception:
        return None

    y = df[target_col]
    X = df.drop(columns=[target_col]).select_dtypes(include=[np.number])
    if X.shape[1] == 0 or len(df) < 20 or y.nunique() < 2:
        return None
    X = X.fillna(0)

    n_feat = getattr(model, "n_features_in_", None)
    if n_feat is not None and X.shape[1] != n_feat:
        return None

    try:
        pred = model.predict(X)
    except Exception:
        return None

    out: dict[str, float] = {}
    try:
        out["accuracy"] = round(float(accuracy_score(y, pred)), 4)
        avg = "macro" if y.nunique() > 2 else "binary"
        out["f1"] = round(float(f1_score(y, pred, average=avg, zero_division=0)), 4)
        out["precision"] = round(float(precision_score(y, pred, average=avg, zero_division=0)), 4)
        out["recall"] = round(float(recall_score(y, pred, average=avg, zero_division=0)), 4)
    except Exception:
        return None
    return out


def _run_benchmark(df, target_col: str) -> dict[str, float] | None:
    """Standard baseline on the committed dataset (NOT the project's model)."""
    import numpy as np
    import pandas as pd
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score, f1_score, make_scorer
    from sklearn.model_selection import StratifiedKFold, cross_val_score
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline

    y_raw = df[target_col]
    X = df.drop(columns=[target_col]).select_dtypes(include=[np.number])
    if X.shape[1] == 0 or len(df) < 20 or y_raw.nunique() < 2:
        return None
    y = pd.factorize(y_raw)[0]

    min_class = int(np.bincount(y).min())
    k = max(2, min(3, min_class))
    if k < 2:
        return None

    try:
        clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
        cv = StratifiedKFold(n_splits=k, shuffle=True, random_state=42)
        acc = float(cross_val_score(clf, X, y, cv=cv, scoring="accuracy").mean())
        f1 = float(cross_val_score(clf, X, y, cv=cv, scoring=make_scorer(f1_score, average="macro", zero_division=0)).mean())
    except Exception:
        return None
    return {"accuracy": round(acc, 4), "f1": round(f1, 4)}


# ---------- media (image / audio) auto-benchmark: class = parent folder name ----------

def _find_class_media(root: Path, exts: set[str]) -> dict[str, list[Path]] | None:
    """Group committed media files by their parent folder (= class label).

    Requires >=2 classes with >= MIN_PER_CLASS readable files each. Folders
    whose names are generic containers (data/, images/, static/...) are not
    treated as classes. Returns None when the repo doesn't qualify.
    """
    groups: dict[str, list[Path]] = {}
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in exts:
            continue
        if p.stat().st_size > 15 * 1024 * 1024:
            continue
        rel_parent = p.parent.relative_to(root)
        if not rel_parent.parts:  # file directly in repo root -> try filename prefix
            cls = _prefix_class(p.name)
            if cls:
                groups.setdefault(cls, []).append(p)
            continue
        label = rel_parent.parts[-1].strip().lower()
        if not label or label.startswith("."):
            continue
        if label in _NON_CLASS_DIRS:
            # generic container folder -> fall back to filename prefix classes
            cls = _prefix_class(p.name)
            if cls:
                groups.setdefault(cls, []).append(p)
            continue
        bucket = groups.setdefault(label, [])
        if len(bucket) < MAX_MEDIA_FILES_PER_CLASS:
            bucket.append(p)

    qualifying = {k: v for k, v in groups.items() if len(v) >= MIN_PER_CLASS}
    if len(qualifying) < 2:
        return None
    ordered = sorted(qualifying.items(), key=lambda kv: len(kv[1]), reverse=True)
    return dict(ordered[:8])


def _cv_scores(X, y) -> dict[str, float] | None:
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score, f1_score, make_scorer  # noqa: F401 (scoring strings)
    from sklearn.model_selection import StratifiedKFold, cross_val_score
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    import numpy as np

    counts = np.bincount(y)
    k = int(max(2, min(3, counts.min())))
    if k < 2 or len(set(y.tolist())) < 2:
        return None
    try:
        clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
        cv = StratifiedKFold(n_splits=k, shuffle=True, random_state=42)
        acc = float(cross_val_score(clf, X, y, cv=cv, scoring="accuracy").mean())
        f1 = float(cross_val_score(clf, X, y, cv=cv, scoring=make_scorer(f1_score, average="macro", zero_division=0)).mean())
    except Exception:
        return None
    return {"accuracy": round(acc, 4), "f1": round(f1, 4)}


def _image_dataset(root: Path):
    """Return (X, y, n_files, n_classes) from committed image folders, or None."""
    import numpy as np

    groups = _find_class_media(root, IMAGE_EXTS)
    if not groups:
        return None
    from PIL import Image

    X, y, used = [], [], 0
    labels: dict[str, int] = {}
    for cls, paths in sorted(groups.items()):
        labels.setdefault(cls, len(labels))
        for p in paths:
            try:
                img = Image.open(p).convert("L").resize((24, 24))
                X.append(np.asarray(img, dtype=np.float32).ravel() / 255.0)
                y.append(labels[cls])
                used += 1
            except Exception:
                continue
    if used < 12 or len(labels) < 2:
        return None
    return np.array(X), np.array(y), used, len(labels)


def _to_wav(src: Path, workdir: Path) -> Path | None:
    """Convert compressed audio (m4a/mp3/flac/ogg) to WAV using whatever the
    host machine provides: ffmpeg first, then macOS's native afconvert.
    Returns the wav path, or None when no decoder is available/it fails.
    """
    import shutil
    import subprocess

    wav_path = workdir / (src.stem + "_pq.wav")
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        try:
            r = subprocess.run(
                [ffmpeg, "-y", "-loglevel", "error", "-i", str(src), "-ar", "16000", "-ac", "1", str(wav_path)],
                capture_output=True, timeout=60,
            )
            if r.returncode == 0 and wav_path.exists():
                return wav_path
        except Exception:
            pass
    af = shutil.which("afconvert")  # macOS built-in
    if af:
        try:
            r = subprocess.run(
                [af, "-f", "WAVE", "-d", "LEI16", str(src), str(wav_path)],
                capture_output=True, timeout=60,
            )
            if r.returncode == 0 and wav_path.exists():
                return wav_path
        except Exception:
            pass
    return None


def _audio_dataset(root: Path):
    """Return (X, y, n_files, n_classes) from committed audio class folders.

    Reads WAV directly; compressed formats (m4a/mp3/flac/ogg) are converted
    via ffmpeg or macOS afconvert when available. Returns
    (dataset_or_None, decode_failures_count) — the caller uses the failure
    count for an actionable recommendation.
    """
    import numpy as np

    groups = _find_class_media(root, AUDIO_EXTS)
    if not groups:
        return None, 0
    from scipy.io import wavfile

    X, y, used, failed = [], [], 0, 0
    labels: dict[str, int] = {}
    for cls, paths in sorted(groups.items()):
        labels.setdefault(cls, len(labels))
        for p in paths:
            source = p
            if p.suffix.lower() not in (".wav", ".wave"):
                conv = _to_wav(p, p.parent)
                if conv is None:
                    failed += 1
                    continue
                source = conv
            try:
                sr, data = wavfile.read(source)
                if data.ndim > 1:
                    data = data.mean(axis=1)
                data = data.astype(np.float64).ravel()
                data = (data - data.mean()) / (data.std() + 1e-9)
                seg = data[: sr * 3] if len(data) > sr * 3 else data
                if len(seg) < sr // 2:  # <0.5s -> unreliable
                    failed += 1
                    continue
                # crude but deterministic spectral signature: 8 windows x 16 bands
                feats: list[float] = []
                w = max(len(seg) // 8, 256)
                for i in range(8):
                    chunk = seg[i * w : (i + 1) * w]
                    if len(chunk) < 64:
                        chunk = np.zeros(max(w, 64))
                    spec = np.abs(np.fft.rfft(chunk)) ** 2
                    bands = np.array_split(spec, 16)
                    feats.extend(float(b.sum() + 1e-12) for b in bands)
                X.append(np.array(feats, dtype=np.float32))
                y.append(labels[cls])
                used += 1
            except Exception:
                failed += 1
                continue
    if used < 6 or len(labels) < 2:
        return None, failed
    return (np.array(X), np.array(y), used, len(labels)), failed


def _media_metrics(X, y, n_files: int, n_classes: int, rel_hint: str):
    scores = _cv_scores(X, y)
    if not scores:
        return []
    out = []
    for lbl_key, lbl in _LABELS:
        if lbl_key in scores:
            m = _metric(
                lbl, _SUFFIX_BM, lbl_key, scores[lbl_key],
                f"committed {rel_hint} ({n_files} files, {n_classes} classes)",
                n_files,
                "",
            )
            out.append(m)
    return out


def _metric(name_label: str, suffix: str, key: str, value: float, rel_data: str, rows: int,
            extra: str) -> Metric:
    source = "auto-benchmark (in-analysis measurement)"
    if suffix == _SUFFIX_ART:
        methodology = (
            f"Loaded the committed model artifact and evaluated it on the committed dataset {rel_data} "
            f"({rows} rows). Really executed during analysis on the machine running ProjectIQ. {extra}"
        )
    else:
        methodology = (
            f"DATASET BENCHMARK — NOT the project's own model: ProjectIQ trained a standard LogisticRegression "
            f"baseline ({'3' if rows >= 60 else '2'}-fold cross-validation) on the committed dataset {rel_data} "
            f"({rows} rows, numeric features). This measures how learnable the committed data is. For the "
            f"project's own model numbers, commit an evaluate.py or a trained model artifact + labeled data. {extra}"
        )
    names = {"accuracy": "Accuracy", "precision": "Precision", "recall": "Recall", "f1": "F1-score", "roc_auc": "ROC-AUC"}
    return Metric(
        analysis_id="",  # set by caller
        project_id="",   # set by caller
        name=f"{name_label}{suffix}",
        value=value,
        unit="ratio",
        category="ml",
        methodology=methodology,
        source=source,
        verification_status=VerificationStatus.experimentally_measured,
        reproducibility=f"re-analyze this project (dataset: {rel_data})",
    )


def maybe_benchmark(project, analysis, user_id: str, root: Path | None) -> dict[str, Any]:
    """Called after static analysis (+ optional eval-script run). Zero user steps.

    Tries, in order: CSV/parquet dataset -> committed image folders ->
    committed audio folders. Whatever form the data takes, ProjectIQ measures
    it automatically and labels the result honestly.
    """
    result: dict[str, Any] = {"status": "nothing_found", "metrics": []}
    if root is None:
        return result

    created: list[Metric] = []
    rel_data: str | None = None
    rel_art: str | None = None

    # ---------- path 1: tabular dataset (optionally + model artifact) ----------
    datasets = _find_datasets(root)
    if datasets:
        data_path = datasets[0]
        rel_data = str(data_path.relative_to(root))
        try:
            df = _load_dataset(data_path)
        except Exception:
            df = None
            analysis.recommendations.append(
                f"Auto-benchmark: dataset {rel_data} could not be parsed (unsupported format or encoding)."
            )
            result["status"] = "dataset_unreadable"

        if df is not None and len(df) >= 20:
            artifact = _find_artifact(root)
            if artifact is not None:
                rel_art = str(artifact.relative_to(root))
                target_col = _pick_target(df)
                values = None
                try:
                    values = _eval_artifact(artifact, df, target_col) if target_col else None
                except Exception:
                    values = None
                if values:
                    for lbl_key, lbl in _LABELS:
                        if lbl_key in values:
                            m = _metric(lbl, _SUFFIX_ART, lbl_key, values[lbl_key], rel_data, len(df),
                                        f"Artifact: {rel_art}.")
                            m.analysis_id, m.project_id = analysis.id, project.id
                            created.append(m)
                else:
                    analysis.recommendations.append(
                        f"Auto-benchmark: committed artifact {rel_art} could not be evaluated on {rel_data} "
                        f"(incompatible feature count/types). Commit an evaluate.py for model-specific numbers."
                    )

            if not created:
                target_col = _pick_target(df)
                values = None
                try:
                    values = _run_benchmark(df, target_col)
                except Exception:
                    values = None
                if values:
                    for lbl_key, lbl in _LABELS:
                        if lbl_key in values:
                            m = _metric(lbl, _SUFFIX_BM, lbl_key, values[lbl_key], rel_data, len(df), "")
                            m.analysis_id, m.project_id = analysis.id, project.id
                            created.append(m)
                    result["status"] = "benchmarked"
                elif result["status"] != "dataset_unreadable":
                    analysis.recommendations.append(
                        f"Auto-benchmark: dataset {rel_data} has no usable numeric feature/target combination "
                        f"for a standard baseline (need >=20 rows, >=2 classes, >=1 numeric column)."
                    )
                    result["status"] = "benchmark_failed"
        elif df is not None:
            result["status"] = "dataset_too_small"

    # ---------- path 2: committed image folders ----------
    if not created:
        try:
            img = _image_dataset(root)
        except Exception:
            img = None
        if img:
            X, y, n_files, n_classes = img
            ms = _media_metrics(X, y, n_files, n_classes, f"image folders ({n_classes} class folders)")
            if ms:
                for m in ms:
                    m.analysis_id, m.project_id = analysis.id, project.id
                created = ms
                rel_data = "image class folders"
                result["status"] = "benchmarked_images"

    # ---------- path 3: committed audio folders ----------
    if not created:
        try:
            aud, audio_failed = _audio_dataset(root)
        except Exception:
            aud, audio_failed = None, 0
        if aud:
            X, y, n_files, n_classes = aud
            ms = _media_metrics(X, y, n_files, n_classes, f"audio folders ({n_classes} class folders)")
            if ms:
                for m in ms:
                    m.analysis_id, m.project_id = analysis.id, project.id
                created = ms
                rel_data = "audio class folders"
                result["status"] = "benchmarked_audio"
        elif audio_failed >= 6:
            analysis.recommendations.append(
                f"Auto-benchmark: {audio_failed} audio files were found but could not be decoded "
                f"(no ffmpeg/afconvert on this machine, or unsupported encoding). Install ffmpeg "
                f"(`brew install ffmpeg`) or upload WAV files, then re-analyze."
            )
            get_store().save_analysis(analysis, user_id)
            result["status"] = "audio_undecodable"

    if not created:
        # Proactive, honest guidance — in-product, so users know exactly what
        # unlocks automatic measurement (no chat needed).
        try:
            from .supabase_ingest import _creds
            sb_connected = user_id in _creds
        except Exception:
            sb_connected = False
        cat = str(getattr(analysis, "detected_category", "") or "")
        if not sb_connected and cat in ("ml", "data_science"):
            analysis.recommendations.append(
                "No measurable data found — ProjectIQ measures automatically the moment data exists. "
                "Connect your app's Supabase Storage (Settings → Data sources; flat filenames like "
                "harsh_c1.wav work) or commit data folders (one folder per class, 3+ files) or an "
                "evaluate.py. Then re-analyze."
            )
            get_store().save_analysis(analysis, user_id)

    if created:
        store = get_store()
        existing = store.list_metrics(analysis.id, user_id)
        kept = [m for m in existing if not (m.name.endswith(_SUFFIX_BM) or m.name.endswith(_SUFFIX_ART))]
        store.replace_metrics(analysis.id, kept + created, user_id)
        analysis.metrics = [m for m in (analysis.metrics or []) if not (m.name.endswith(_SUFFIX_BM) or m.name.endswith(_SUFFIX_ART))] + created
        store.save_analysis(analysis, user_id)
        store.log_activity(
            "auto_benchmark_completed",
            {"project": project.name, "dataset": rel_data, "artifact": rel_art,
             "metrics": [m.name for m in created]},
            user_id=user_id,
            project_id=project.id,
        )
    result["metrics"] = [m.name for m in created]
    return result
