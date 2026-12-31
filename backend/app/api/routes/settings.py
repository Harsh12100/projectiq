"""Profile settings + account deletion — per verified user."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ...core.auth import get_user_id, require_user
from ...core.config import get_settings
from ...models.schemas import ProfilePatch
from ...services.store import get_store

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
def get_settings_route(user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    store = get_store()
    profile = store.get_profile(uid)
    if not profile.get("email"):
        profile["email"] = "you@example.com" if get_settings().demo_mode else ""
    return {
        "profile": profile,
        "github_connected": bool(get_settings().github_pat),
    }


@router.patch("/profile")
def patch_profile(body: ProfilePatch, user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    store = get_store()
    profile = store.patch_profile(uid, {"full_name": body.full_name, "headline": body.headline})
    return {"ok": True, "profile": profile}


@router.delete("/account")
def delete_account(user_id: str | None = Depends(get_user_id)):
    """Permanently delete the account and all associated data.

    Cascades via FK: projects → analyses → metrics/bullets; activity_logs and
    profile rows are removed by the schema's cascade rules. Extracted files
    under the workspace dir are erased for every owned project first.
    """
    uid = require_user(user_id)
    s = get_settings()
    if not s.auth_enabled:
        raise HTTPException(status_code=400, detail="Account deletion requires a configured authentication backend.")
    store = get_store()
    # erase local extraction dirs for owned projects before the cascade
    for p in store.list_projects(uid):
        from ...services.zip import delete_extraction

        delete_extraction(p.id)
    ok = store.delete_user(uid)
    if not ok:
        raise HTTPException(status_code=503, detail="Couldn't complete deletion right now — please try again or contact support.")
    return {"ok": True}
