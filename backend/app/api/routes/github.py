"""GitHub endpoints: status, token connect (paste PAT), repos, analyze."""
from __future__ import annotations

import re
import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

from ...core.auth import get_user_id, require_user
from ...core.config import get_settings
from ...core.security import check_rate_limit
from ...models.schemas import Project, SourceType
from ...services.github import (
    GitHubError, clear_user_token, download_zipball, effective_token,
    get_username, list_repos, save_user_token,
)
from ...services.store import get_store
from .analyze import analyze_zip_payload, _rate_or_429

router = APIRouter(prefix="/github", tags=["github"])

FULL_NAME_RE = re.compile(
    r"^[A-Za-z0-9](?:[A-Za-z0-9_\-]*[A-Za-z0-9])?(\.[A-Za-z0-9](?:[A-Za-z0-9_\-]*[A-Za-z0-9])?)?/"
    r"[A-Za-z0-9](?:[A-Za-z0-9_.\-]*[A-Za-z0-9_\-])?$"
)


@router.get("/status")
def github_status(user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    s = get_settings()
    username = get_username(uid)
    connected = bool(effective_token(uid))
    return {
        "connected": connected,
        "username": username or ("workspace token" if (connected and not username) else None),
        "via_env": connected and not username and bool(s.github_pat),
    }


@router.post("/token")
def github_save_token(request: Request, body: dict, user_id: str | None = Depends(get_user_id)):
    """Validate a fine-grained PAT and store it (server memory, encrypted)."""
    _rate_or_429(request)
    uid = require_user(user_id)
    token = ((body or {}).get("token") or "").strip()
    if not token:
        raise HTTPException(status_code=400, detail="Paste your GitHub token first.")
    try:
        username = save_user_token(uid, token)
    except GitHubError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        raise HTTPException(status_code=502, detail="GitHub is unreachable right now — please try again shortly.")
    return {"ok": True, "username": username}


@router.delete("/token")
def github_disconnect(user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    cleared = clear_user_token(uid)
    if not cleared and get_settings().github_pat:
        return {"ok": True, "note": "Server-wide token is configured via environment; disconnect applies to pasted tokens only."}
    return {"ok": cleared}


@router.get("/repos")
def github_repos(user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    token = effective_token(uid)
    if not token:
        raise HTTPException(
            status_code=400,
            detail="Connect GitHub first: Settings → Connected accounts → paste a read-only token. Public repos can also be analyzed by typing owner/name.",
        )
    try:
        repos = list_repos(token)
    except GitHubError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        raise HTTPException(status_code=502, detail="GitHub is unreachable right now — please try again shortly.")
    return {"repos": repos, "username": get_username(uid)}


@router.post("/analyze")
def analyze_github_repo(request: Request, body: dict, user_id: str | None = Depends(get_user_id)):
    """Fetch a repository's default branch and run the full analysis pipeline."""
    _rate_or_429(request)
    uid = require_user(user_id)
    full_name = ((body or {}).get("full_name") or "").strip().strip("/")
    if not FULL_NAME_RE.match(full_name):
        raise HTTPException(status_code=400, detail="Enter the repository as owner/name — for example: pallets/flask.")

    store = get_store()
    project = Project(
        name=full_name.split("/")[-1][:120],
        description=f"GitHub repository {full_name} (default branch)",
        source_type=SourceType.github,
        github_url=f"https://github.com/{full_name}",
    )

    tmp_dir = Path(tempfile.mkdtemp(prefix="pq_gh_"))
    try:
        try:
            zip_path = download_zipball(full_name, effective_token(uid), tmp_dir)
        except GitHubError as e:
            msg = str(e)
            if "not found or not accessible" in msg:
                raise HTTPException(status_code=404, detail="That repository doesn't exist or isn't accessible with your current GitHub connection.")
            if "rate limit" in msg.lower():
                raise HTTPException(status_code=429, detail=msg)
            if "download limit" in msg:
                raise HTTPException(status_code=413, detail=msg)
            raise HTTPException(status_code=400, detail=msg)
        out = analyze_zip_payload(project, zip_path, uid)
        out["project"].description = f"GitHub repository {full_name} · {out['extraction']['file_count']} files analyzed"
        store.save_project(out["project"], uid)
        return out
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@router.post("/connect")
def github_connect(request: Request, body: dict):
    """Optional OAuth flow (only needed when GITHUB_CLIENT_ID/SECRET are set)."""
    _rate_or_429(request)
    code = (body or {}).get("code")
    if not code:
        raise HTTPException(status_code=400, detail="Missing OAuth code.")
    s = get_settings()
    if not (s.github_app_client_id and s.github_client_secret):
        raise HTTPException(status_code=501, detail="OAuth isn't configured — use the token connection in Settings instead.")
    from ...services.github import get_access_token

    try:
        token = get_access_token(code)
        return {"ok": True}
    except GitHubError:
        raise HTTPException(status_code=400, detail="GitHub authorization failed — please try connecting again.")
