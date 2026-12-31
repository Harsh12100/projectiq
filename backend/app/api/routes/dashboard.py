"""Dashboard + activity endpoints — owner-scoped."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ...core.auth import get_user_id, require_user
from ...core.config import get_settings
from ...services.store import get_store

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
def dashboard(user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    store = get_store()
    stats = store.dashboard_stats(uid)
    return {**stats, "demo": get_settings().demo_mode}


@router.get("/activity")
def activity(user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    store = get_store()
    return {"activity": store.list_activity(uid)[:50]}
