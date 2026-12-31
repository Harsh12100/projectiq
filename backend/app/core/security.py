"""Security helpers: rate limiting, secret detection, token encryption.

Rate limiting uses Redis when REDIS_URL is configured (multi-instance safe),
otherwise an in-process sliding window (single container). The analysis
pipeline never executes uploaded code.
"""
from __future__ import annotations

import base64
import re
import time
from collections import defaultdict, deque

from .config import get_settings

# ---------------------------------------------------------------------------
# Rate limiting
# ---------------------------------------------------------------------------
_buckets: dict[str, deque[float]] = defaultdict(deque)
_redis_client = None
_redis_checked = False


def _get_redis():
    global _redis_client, _redis_checked
    if not _redis_checked:
        _redis_checked = True
        url = get_settings().redis_url
        if url:
            try:
                import redis as redis_lib

                _redis_client = redis_lib.Redis.from_url(url, socket_timeout=2)
                _redis_client.ping()
            except Exception:
                _redis_client = None  # fall back to in-memory
    return _redis_client


def check_rate_limit(key: str) -> bool:
    """Return False if the caller exceeded the per-minute limit."""
    s = get_settings()
    r = _get_redis()
    if r is not None:
        try:
            window_key = f"rl:{key}:{int(time.time() // 60)}"
            pipe = r.pipeline()
            pipe.incr(window_key)
            pipe.expire(window_key, 120)
            count = pipe.execute()[0]
            return int(count) <= s.rate_limit_per_minute
        except Exception:
            pass  # Redis hiccup -> in-memory path
    now = time.time()
    bucket = _buckets[key]
    while bucket and now - bucket[0] > 60:
        bucket.popleft()
    if len(bucket) >= s.rate_limit_per_minute:
        return False
    bucket.append(now)
    return True


# ---------------------------------------------------------------------------
# Secret / credential detection (flags obvious secrets in uploaded code)
# ---------------------------------------------------------------------------
_SECRET_PATTERNS = [
    ("AWS access key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("Private key block", re.compile(r"-----BEGIN (RSA|EC|OPENSSH|PGP) PRIVATE KEY-----")),
    ("Generic API key assignment", re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}['\"]")),
    ("Slack token", re.compile(r"xox[baprs]-[A-Za-z0-9\-]{10,}")),
    ("Stripe key", re.compile(r"sk_live_[0-9A-Za-z]{16,}")),
    ("Google API key", re.compile(r"AIza[0-9A-Za-z\-_]{35}")),
    ("JWT literal", re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}")),
    ("Bearer token literal", re.compile(r"(?i)bearer\s+[A-Za-z0-9\-_.]{20,}")),
]


def scan_for_secrets(text: str) -> list[str]:
    """Return names of secret categories detected in the given text (no values)."""
    found = []
    for name, pattern in _SECRET_PATTERNS:
        if pattern.search(text):
            found.append(name)
    return found


# ---------------------------------------------------------------------------
# Token encryption (Fernet when a key is configured; dev fallback otherwise)
# ---------------------------------------------------------------------------
def _fernet():
    key = get_settings().token_encryption_key
    if not key:
        return None
    try:
        from cryptography.fernet import Fernet

        return Fernet(key.encode())
    except Exception:
        return None


def encrypt_token(token: str) -> str:
    f = _fernet()
    if not f:
        # Dev fallback: base64 obfuscation. Configure TOKEN_ENCRYPTION_KEY for real encryption.
        return "b64:" + base64.b64encode(token.encode()).decode()
    return "enc:" + f.encrypt(token.encode()).decode()


def decrypt_token(blob: str) -> str:
    if blob.startswith("enc:"):
        f = _fernet()
        if f:
            return f.decrypt(blob[4:].encode()).decode()
        raise ValueError("Encrypted token but no encryption key configured")
    if blob.startswith("b64:"):
        return base64.b64decode(blob[4:].encode()).decode()
    return blob
