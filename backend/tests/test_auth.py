"""Auth token verification tests: HS256 secret mode + JWKS (asymmetric) mode."""
import datetime
import http.server
import json
import threading

import jwt as pyjwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException

from app.core.auth import verify_supabase_token
from app.core.config import get_settings

SECRET = "test-secret-key-0123456789-abcdef012345"


def _hs_token(sub: str = "u1", **overrides) -> str:
    payload = {
        "sub": sub,
        "role": "authenticated",
        "aud": "authenticated",
        "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1),
    }
    payload.update(overrides)
    return pyjwt.encode(payload, SECRET, algorithm="HS256")


@pytest.fixture
def hs_settings(monkeypatch):
    monkeypatch.setenv("SUPABASE_JWT_SECRET", SECRET)
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_KEY", raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_hs256_valid(hs_settings):
    assert verify_supabase_token(_hs_token()) == "u1"


def test_hs256_expired(hs_settings):
    tok = _hs_token(exp=datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=2))
    with pytest.raises(HTTPException) as exc:
        verify_supabase_token(tok)
    assert "expired" in exc.value.detail.lower()


def test_hs256_wrong_secret(hs_settings):
    tok = pyjwt.encode(
        {"sub": "u1", "aud": "authenticated", "exp": datetime.datetime.now(datetime.timezone.utc).timestamp() + 3600},
        "different-secret-different-secret-1234",
        algorithm="HS256",
    )
    with pytest.raises(HTTPException):
        verify_supabase_token(tok)


def test_hs256_garbage(hs_settings):
    with pytest.raises(HTTPException):
        verify_supabase_token("not.a.token")


def test_wrong_audience_rejected(hs_settings):
    tok = _hs_token(aud="service_role")
    with pytest.raises(HTTPException):
        verify_supabase_token(tok)


# ---------------------------------------------------------------------------
# JWKS mode (Supabase asymmetric signing keys, ES256) served over local HTTP
# ---------------------------------------------------------------------------
def test_jwks_es256_valid_and_tampered(monkeypatch):
    from jwt.algorithms import ECAlgorithm

    priv = ec.generate_private_key(ec.SECP256R1())
    jwk = json.loads(ECAlgorithm.to_jwk(priv.public_key()))
    jwk.update({"kid": "test-key", "alg": "ES256", "use": "sig"})
    jwks = {"keys": [jwk]}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps(jwks).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # silence test output
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    monkeypatch.setenv("SUPABASE_JWT_SECRET", "")
    monkeypatch.setenv("SUPABASE_URL", f"http://127.0.0.1:{server.server_port}")
    get_settings.cache_clear()
    try:
        claims = {
            "sub": "u2",
            "role": "authenticated",
            "aud": "authenticated",
            "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1),
        }
        tok = pyjwt.encode(claims, priv, algorithm="ES256", headers={"kid": "test-key"})
        assert verify_supabase_token(tok) == "u2"

        tampered = tok[:-3] + "xxx"
        with pytest.raises(HTTPException):
            verify_supabase_token(tampered)
    finally:
        server.shutdown()
        get_settings.cache_clear()
