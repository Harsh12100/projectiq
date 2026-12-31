"""JWT verification for Supabase Auth tokens.

Supports BOTH Supabase signing modes automatically:
  * HS256 legacy shared secret (SUPABASE_JWT_SECRET)
  * asymmetric keys (ES256/RS256) via the project's JWKS endpoint

When Supabase is configured, every data endpoint requires a valid Bearer
token; the verified `sub` scopes all data access. Without Supabase, endpoints
run in a single shared anonymous workspace (local demo).
"""
from __future__ import annotations

from typing import Optional

import jwt as pyjwt
from fastapi import Depends, HTTPException, Request

from .config import ANONYMOUS_USER_ID, get_settings


def _extract_token(request: Request) -> Optional[str]:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip() or None
    return None


def _decode_hs256(token: str, secret: str) -> dict:
    return pyjwt.decode(
        token,
        secret,
        algorithms=["HS256"],
        audience="authenticated",
        options={"require": ["exp", "sub"]},
    )


def _decode_jwks(token: str, supabase_url: str) -> dict:
    client = pyjwt.PyJWKClient(
        f"{supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json",
        cache_keys=True,
    )
    signing_key = client.get_signing_key_from_jwt(token)
    return pyjwt.decode(
        token,
        signing_key.key,
        algorithms=["ES256", "RS256"],
        audience="authenticated",
        options={"require": ["exp", "sub"]},
    )


def verify_supabase_token(token: str) -> str:
    """Verify a Supabase access token; return the user id (sub). Raises 401."""
    s = get_settings()
    if s.supabase_jwt_secret:
        try:
            return _decode_hs256(token, s.supabase_jwt_secret)["sub"]
        except pyjwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Your session expired — please sign in again.")
        except pyjwt.InvalidTokenError:
            if not s.supabase_url:
                raise HTTPException(status_code=401, detail="Invalid session — please sign in again.")
            # fall through to JWKS (dashboard may have rotated to asymmetric keys)
    if s.supabase_url:
        try:
            return _decode_jwks(token, s.supabase_url)["sub"]
        except pyjwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Your session expired — please sign in again.")
        except Exception:
            raise HTTPException(status_code=401, detail="Invalid session — please sign in again.")
    raise HTTPException(status_code=401, detail="Invalid session — please sign in again.")


def get_user_id(request: Request) -> Optional[str]:
    """FastAPI dependency: verified user id, None when auth is disabled."""
    s = get_settings()
    if not s.auth_enabled:
        return None
    token = _extract_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="Sign in to continue.")
    return verify_supabase_token(token)


def require_user(user_id: Optional[str]) -> str:
    """Resolve the workspace owner id for store operations."""
    return user_id or ANONYMOUS_USER_ID
