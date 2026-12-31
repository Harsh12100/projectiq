"""Supabase Connect: the user connects THEIR Supabase project (the same one
their app stores data in) and ProjectIQ automatically pulls committed media
samples (audio/image class folders from Storage) during every analysis —
zero manual steps after connecting.

Permission model, same as the GitHub token vault:
- credentials pasted once in Settings, encrypted at rest (Fernet), per-user
- used ONLY to download small media samples for measurement
- DELETE disconnects; nothing is stored beyond the encrypted credential

Ownership: the connected bucket is bound to the project it was first
successfully measured for. Other projects never ingest from it (their
analyses stay honest — no borrowed benchmark numbers), and stale ingested
samples are cleaned from other projects' re-runs.
"""
from __future__ import annotations

import io
import re
import shutil
from typing import Any, Optional

from ..core.security import decrypt_token, encrypt_token

# --- per-user connection vault (server memory only, encrypted at rest) ---
_creds: dict[str, str] = {}  # user_id -> encrypted "url|service_key"
# uid -> {"project_id", "project_name", "classes": [lower class names]}:
# the bucket belongs to THIS project until reconnect/disconnect.
_bound: dict[str, dict[str, Any]] = {}

MAX_FILES_PER_CLASS = 12
MAX_CLASSES = 8
MAX_FILE_BYTES = 15 * 1024 * 1024
MAX_TOTAL_FILES = 120

AUDIO_EXTS = {".wav", ".wave", ".m4a", ".mp3", ".flac", ".ogg"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
MEDIA_EXTS = AUDIO_EXTS | IMAGE_EXTS

# generic folder names / filename prefixes that are containers, not classes
_NON_CLASS_DIRS = {
    "data", "dataset", "datasets", "images", "image", "img", "audio", "audio_samples",
    "samples", "sample", "clips", "wav", "files", "media", "assets", "static", "public",
    "icons", "logo", "logos", "test", "tests", "screenshots", "uploads", "tmp", "eval_data",
    # evaluation harness trees: the project's own evaluate.py consumes these;
    # they are not dataset-benchmark classes (repo-committed test_data included)
    "test_data", "genuine", "strangers", "proxy_test",
}
_NON_CLASS_PREFIXES = {
    "screenshot", "img", "icon", "logo", "audio", "clip", "voice", "sample", "recording",
    "test", "file", "image", "wav", "media", "asset", "temp", "photo", "pic",
}


def _prefix_class(name: str) -> Optional[str]:
    """harsh_c1.wav -> 'harsh'; img_01.png -> None (generic)."""
    stem = name.rsplit(".", 1)[0]
    for sep in ("_", "-"):
        if sep in stem:
            head = stem.split(sep, 1)[0].strip().lower()
            if len(head) >= 3 and any(c.isalpha() for c in head) and not head.isdigit() \
                    and head not in _NON_CLASS_DIRS and head not in _NON_CLASS_PREFIXES:
                return head
    return None


class SupabaseConnectError(Exception):
    """User-facing connection error (bad URL, rejected key, no storage)."""


def _parse(url: str, key: str) -> tuple[str, str]:
    url = (url or "").strip().rstrip("/")
    key = (key or "").strip()
    if not url.startswith("https://") or ".supabase.co" not in url:
        raise SupabaseConnectError("Project URL must look like https://xxxx.supabase.co")
    if not key or len(key) < 20:
        raise SupabaseConnectError("Paste the service_role key (Settings → API → service_role secret).")
    return url, key


def _client(url: str, key: str):
    from supabase import create_client

    return create_client(url, key)


def _extract_bucket_name(bucket: Any) -> Optional[str]:
    for attr in ("name",):
        v = getattr(bucket, attr, None)
        if isinstance(v, str) and v:
            return v
    if isinstance(bucket, dict):
        return bucket.get("name")
    return None


def _walk_class_folders(sb: Any, bucket: str, max_depth: int = 2) -> dict[str, list[dict]]:
    """Return {class_label: [file objects]}.

    Class labels come from, in order of preference:
    1. real folder names (alice/c1.wav -> alice)
    2. filename prefixes when files sit in root or generic folders
       (alice_c1.wav -> alice) — so flat Storage still works, zero organizing
    """
    groups: dict[str, list[dict]] = {}
    root_list = sb.storage.from_(bucket).list()

    def _is_folder(obj: dict) -> bool:
        return obj.get("id") in (None, "") and not obj.get("metadata")

    def _is_media_file(obj: dict) -> bool:
        name = str(obj.get("name", ""))
        meta = obj.get("metadata") or {}
        size = meta.get("size")
        return ("." in name and name.rsplit(".", 1)[-1].lower() in {e.lstrip(".") for e in MEDIA_EXTS}
                and (size is None or (isinstance(size, int) and 0 < size <= MAX_FILE_BYTES)))

    def _add(label: str, obj: dict, storage_path: str) -> None:
        if label and not label.startswith(".") and label not in _NON_CLASS_DIRS:
            entry = dict(obj)
            entry["_path"] = storage_path  # original key for download()
            bucket_list = groups.setdefault(label, [])
            if len(bucket_list) < MAX_FILES_PER_CLASS:
                bucket_list.append(entry)

    for top in root_list:
        if not isinstance(top, dict):
            continue
        if _is_folder(top):
            folder = str(top.get("name", ""))
            if not folder or folder.startswith("."):
                continue
            try:
                sub = sb.storage.from_(bucket).list(folder)
            except Exception:
                continue
            generic = folder.strip().lower() in _NON_CLASS_DIRS
            for obj in sub:
                if not (isinstance(obj, dict) and _is_media_file(obj)):
                    continue
                fname = str(obj.get("name", ""))
                if generic:
                    cls = _prefix_class(fname)
                    if cls:
                        _add(cls, obj, f"{folder}/{fname}")
                else:
                    _add(folder, obj, f"{folder}/{fname}")
        elif _is_media_file(top):
            cls = _prefix_class(str(top.get("name", "")))
            if cls:
                _add(cls, top, str(top.get("name", "")))
    return groups


def probe(uid: str) -> dict[str, Any]:
    """List buckets and class-folders the connection can measure."""
    raw = _creds.get(uid)
    if not raw:
        return {"connected": False, "url_masked": None, "buckets": []}
    try:
        url, key = decrypt_token(raw).split("|", 1)
    except Exception:
        return {"connected": False, "url_masked": None, "buckets": []}
    try:
        sb = _client(url, key)
        buckets = sb.storage.list_buckets()
    except Exception as e:  # noqa: BLE001
        raise SupabaseConnectError(f"Connection failed: {e}") from e

    out: list[dict[str, Any]] = []
    for b in buckets or []:
        name = _extract_bucket_name(b)
        if not name:
            continue
        try:
            groups = _walk_class_folders(sb, name)
        except Exception:
            groups = {}
        classes = {k: len(v) for k, v in groups.items() if k != "__root__"}
        out.append({"name": name, "classes": classes})
    b = _bound.get(uid)
    return {
        "connected": True,
        "url_masked": url.replace(url.split("//")[1].split(".")[0], "••••"),
        "buckets": out,
        "bound": {"project_id": b["project_id"], "project_name": b["project_name"]} if b else None,
    }


def connect(uid: str, url: str, service_key: str) -> dict[str, Any]:
    """Validate and store the connection; return what was found (live probe)."""
    u, k = _parse(url, service_key)
    raw = encrypt_token(f"{u}|{k}")
    _creds[uid] = raw
    _bound.pop(uid, None)  # fresh connection = fresh ownership decision
    try:
        return probe(uid)
    except SupabaseConnectError:
        _creds.pop(uid, None)
        raise


def disconnect(uid: str) -> bool:
    _bound.pop(uid, None)
    return _creds.pop(uid, None) is not None


# ---------------------------------------------------------------- ownership

# Strong modality signals: a repo must actually speak audio/image before the
# connected bucket's samples are pulled into it. Generic apps (a chat UI, a
# CRUD API) never borrow another app's biometric data.
_AUDIO_LIB_RE = re.compile(
    r"(pyaudio|speech_recognition|speechrecognition|librosa|soundfile|torchaudio|pydub|"
    r"vosk|wavfile|whisper|coqui|mfcc|speaker_?recog|voice_?recog|speech_?recog)",
    re.I,
)
_IMAGE_LIB_RE = re.compile(
    r"(opencv|cv2\.|face_recognition|face-recognition|deepface|insightface|torchvision|"
    r"facial|face_?detect|face_?recogn|liveness|anti-?spoof|mediapipe|feret)",
    re.I,
)
_MEDIA_NAME_RE = re.compile(
    r"(voice|speech|speaker|asr|biometric|attendance|liveness|face)", re.I
)
# biometric-attendance domain words INSIDE code: Upastithi-style apps speak
# attendance/students even when the audio lib lives behind a wrapper module
_BIO_CONTEXT_RE = re.compile(
    r"(attendance|enroll|student|proxy|roll_?no|present_?mark|absent)", re.I
)


def modality_signals(file_paths: list[str], file_contents: list[str], project_name: str) -> dict[str, bool]:
    """Does THIS repo plausibly work with audio or face/image sample data?

    Checks imports/code text, committed media files, and strong name hints.
    Generous on real signals, blind to generic words like 'talk' or 'call'."""
    joined_names = " ".join(file_paths)
    joined_code = "\n".join(file_contents)
    name_hit = bool(_MEDIA_NAME_RE.search(project_name or ""))
    bio_context = bool(_BIO_CONTEXT_RE.search(joined_code))
    audio = bool(
        _AUDIO_LIB_RE.search(joined_code)
        or _AUDIO_LIB_RE.search(joined_names)
        or any(p.lower().endswith(tuple(AUDIO_EXTS)) for p in file_paths)
        or name_hit
        or bio_context
    )
    image = bool(
        _IMAGE_LIB_RE.search(joined_code)
        or _IMAGE_LIB_RE.search(joined_names)
        or any(p.lower().endswith(tuple(IMAGE_EXTS)) for p in file_paths)
        or (name_hit and "face" in (project_name or "").lower())
        or bio_context
    )
    return {"audio": audio, "image": image}


def bound_for(uid: str) -> dict[str, Any] | None:
    return _bound.get(uid)


def _eligible(uid: str, project_id: str, signals: dict[str, bool]) -> bool:
    """Ingest eligibility: modality match + bucket not owned by another project."""
    if not (signals.get("audio") or signals.get("image")):
        return False
    b = _bound.get(uid)
    if b and b["project_id"] != project_id:
        return False
    return True


def cleanup_for(uid: str, root, project_id: str) -> bool:
    """Remove samples previously ingested into a project that does not own the
    bucket. Only deletes when the folder's class dirs all belong to the bound
    bucket (never touches a repo's own committed data with other classes)."""
    b = _bound.get(uid)
    if not b or b["project_id"] == project_id:
        return False
    ed = root / "eval_data"
    try:
        if not ed.is_dir():
            return False
        class_dirs = sorted(d.name.lower() for d in ed.iterdir() if d.is_dir())
        if not class_dirs or not set(class_dirs) <= set(b["classes"]):
            return False
        shutil.rmtree(ed)
        return True
    except Exception:
        return False


def ingest_media(uid: str, root, project_id: str = "", project_name: str = "",
                 signals: dict[str, bool] | None = None) -> Optional[dict[str, Any]]:
    """Download class-organized media samples into root/eval_data/<class>/.

    Eligibility: the repo must be audio/face-capable (modality_signals) and
    the connected bucket must not be bound to another project. On success the
    bucket binds to THIS project; a marker file records what we materialized.
    Returns {"files": n, "classes": [...]} or None when not connected /
    not eligible / empty. Never raises: a broken connection must not fail
    the analysis.
    """
    raw = _creds.get(uid)
    if not raw:
        return None
    signals = signals or {"audio": True, "image": True}
    if not _eligible(uid, project_id, signals):
        return None
    try:
        url, key = decrypt_token(raw).split("|", 1)
    except Exception:
        return None

    target_root = root / "eval_data"
    try:
        sb = _client(url, key)
        buckets = sb.storage.list_buckets()
    except Exception:
        return None

    downloaded, classes_seen = 0, []
    class_names: set[str] = set()
    try:
        for b in buckets or []:
            name = _extract_bucket_name(b)
            if not name or downloaded >= MAX_TOTAL_FILES:
                continue
            try:
                groups = _walk_class_folders(sb, name)
            except Exception:
                continue
            for folder, entries in sorted(groups.items()):
                if folder == "__root__":
                    continue
                if len(entries) < 3:  # MIN_PER_CLASS: too few samples to mean anything
                    continue
                class_name = folder.strip().lower().replace(" ", "_")[:60]
                if not class_name or class_name.startswith("."):
                    continue
                if downloaded >= MAX_TOTAL_FILES:
                    break
                class_dir = target_root / class_name
                made = 0
                for obj in entries:
                    if downloaded >= MAX_TOTAL_FILES or made >= MAX_FILES_PER_CLASS:
                        break
                    fname = str(obj.get("name", ""))
                    ext = "." + fname.rsplit(".", 1)[-1].lower() if "." in fname else ""
                    if ext not in MEDIA_EXTS:
                        continue
                    storage_path = str(obj.get("_path") or f"{folder}/{fname}")
                    try:
                        data = sb.storage.from_(name).download(storage_path)
                        if not isinstance(data, (bytes, bytearray)):
                            data = bytes(data)
                        if len(data) > MAX_FILE_BYTES:
                            continue
                        class_dir.mkdir(parents=True, exist_ok=True)
                        (class_dir / fname).write_bytes(bytes(data))
                        made += 1
                        downloaded += 1
                    except Exception:
                        continue
                if made >= 3:
                    classes_seen.append(f"{name}/{class_name} ({made})")
                    class_names.add(class_name)
    except Exception:
        pass

    if not classes_seen:
        return None
    # bind the bucket to THIS project (it proved to own the measurable data)
    _bound[uid] = {
        "project_id": project_id,
        "project_name": project_name or project_id,
        "classes": sorted(class_names),
    }
    try:
        (target_root / ".projectiq_ingest").write_text(project_id)
    except Exception:
        pass
    return {"files": downloaded, "classes": classes_seen}
