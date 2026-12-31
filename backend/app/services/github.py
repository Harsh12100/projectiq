"""GitHub integration — simple, local-friendly connection.

Model:
  * User creates a fine-grained PAT (Contents: Read-only) and pastes it in
    Settings → Connected accounts. Backend validates it, keeps it in server
    memory (encrypted, never sent back to the browser) and uses it to list
    ALL the user's repositories and analyze private repos.
  * Optional server-wide GITHUB_PAT env is a fallback.
  * Public repos can always be analyzed without any token (owner/repo input).

No OAuth app setup needed. No demo/sample repository lists.
"""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Optional

import httpx

from ..core.config import get_settings
from ..core.security import decrypt_token, encrypt_token
from ..models.schemas import RepoInfo

GITHUB_API = "https://api.github.com"


class GitHubError(Exception):
    pass


# --- per-user token vault (server memory only, encrypted at rest) ---
_lock = threading.Lock()
_tokens: dict[str, str] = {}     # user_id -> encrypted token
_usernames: dict[str, str] = {}  # user_id -> github login


def _headers(token: Optional[str]) -> dict[str, str]:
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def validate_token(token: str) -> str:
    """Check the token against GitHub; return the username it belongs to."""
    try:
        with httpx.Client(timeout=15) as client:
            resp = client.get(f"{GITHUB_API}/user", headers=_headers(token))
    except Exception:
        raise GitHubError("GitHub is unreachable right now — please try again shortly.")
    if resp.status_code == 401:
        raise GitHubError("GitHub rejected that token. Make sure it's a fine-grained token with 'Contents: Read-only' permission.")
    if resp.status_code == 403:
        raise GitHubError("GitHub rate limit reached — wait a minute and try again.")
    if resp.status_code != 200:
        raise GitHubError("Token check failed on GitHub's side — please try again.")
    login = resp.json().get("login")
    if not login:
        raise GitHubError("Token validated but GitHub didn't return the username.")
    return login


def save_user_token(user_id: str, token: str) -> str:
    login = validate_token(token)
    with _lock:
        _tokens[user_id] = encrypt_token(token)
        _usernames[user_id] = login
    return login


def get_user_token(user_id: str) -> Optional[str]:
    enc = _tokens.get(user_id)
    if not enc:
        return None
    try:
        return decrypt_token(enc)
    except Exception:
        return None


def get_username(user_id: str) -> Optional[str]:
    return _usernames.get(user_id)


def clear_user_token(user_id: str) -> bool:
    with _lock:
        had = user_id in _tokens
        _tokens.pop(user_id, None)
        _usernames.pop(user_id, None)
    return had


def effective_token(user_id: str) -> Optional[str]:
    """Stored user token first, then the server-wide env fallback."""
    return get_user_token(user_id) or get_settings().github_pat or None


# ---------------------------------------------------------------------------
# Repository access
# ---------------------------------------------------------------------------

def list_repos(token: Optional[str]) -> list[dict[str, Any]]:
    """All repositories the token can access (owner + collaborator)."""
    repos: list[dict[str, Any]] = []
    url = f"{GITHUB_API}/user/repos?per_page=100&sort=updated&affiliation=owner,collaborator"
    with httpx.Client(timeout=20) as client:
        while url:
            resp = client.get(url, headers=_headers(token))
            if resp.status_code == 401:
                raise GitHubError("GitHub token invalid or expired — reconnect your account in Settings.")
            resp.raise_for_status()
            batch = resp.json()
            repos.extend(batch)
            url = None
            for link in (resp.headers.get("Link") or "").split(","):
                if 'rel="next"' in link:
                    url = link[link.find("<") + 1 : link.find(">")]
    return [
        {
            "id": r["id"], "full_name": r["full_name"], "name": r["name"],
            "description": r.get("description"), "private": r.get("private", False),
            "language": r.get("language"), "default_branch": r.get("default_branch", "main"),
            "html_url": r["html_url"], "updated_at": r.get("updated_at"),
        }
        for r in repos
    ]


def download_zipball(full_name: str, token: Optional[str] = None, dest_dir: Path | None = None) -> Path:
    """Download a repository's default-branch zipball to dest_dir/repo.zip."""
    s = get_settings()
    dest_dir = dest_dir or (Path("/tmp") / "projectiq_gh")
    dest_dir.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=120, follow_redirects=True) as client:
        resp = client.get(f"{GITHUB_API}/repos/{full_name}/zipball", headers=_headers(token))
    if resp.status_code == 404:
        raise GitHubError(f"Repository '{full_name}' not found or not accessible with the current token.")
    if resp.status_code == 401:
        raise GitHubError("GitHub token invalid or expired — reconnect your account in Settings.")
    if resp.status_code == 403:
        raise GitHubError("GitHub rate limit exceeded. Connect your account in Settings for a higher limit, or try again later.")
    resp.raise_for_status()
    if len(resp.content) > s.max_download_mb * 1024 * 1024:
        raise GitHubError(f"Repository archive exceeds the {s.max_download_mb} MB download limit.")
    zip_path = dest_dir / f"{full_name.replace('/', '__')}.zip"
    zip_path.write_bytes(resp.content)
    return zip_path


def get_access_token(code: str) -> str:
    """OAuth code exchange (kept for the optional 'Connect GitHub' OAuth flow)."""
    s = get_settings()
    if not (s.github_app_client_id and s.github_client_secret):
        raise GitHubError("GitHub OAuth is not configured (set GITHUB_CLIENT_ID / GITHUB_CLIENT_SECRET).")
    with httpx.Client(timeout=15) as client:
        resp = client.post(
            "https://github.com/login/oauth/access_token",
            json={"client_id": s.github_app_client_id, "client_secret": s.github_client_secret, "code": code},
            headers={"Accept": "application/json"},
        )
    data = resp.json()
    token = data.get("access_token")
    if not token:
        raise GitHubError(data.get("error_description", "OAuth token exchange failed"))
    return token
