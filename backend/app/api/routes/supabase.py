"""Supabase Connect endpoints — user grants ProjectIQ read access to THEIR
Supabase storage so analysis can auto-ingest + auto-measure committed samples.
Same vault model as the GitHub token connection: encrypted at rest, per-user,
DELETE disconnects.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ...core.auth import get_user_id, require_user
from ...services.supabase_ingest import (
    SupabaseConnectError,
    connect,
    disconnect,
    probe,
)

router = APIRouter(tags=["supabase"])


@router.get("/supabase/status")
def supabase_status(user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    try:
        return probe(uid)
    except SupabaseConnectError as e:
        return {"connected": True, "url_masked": None, "buckets": [], "error": str(e)}


@router.post("/supabase/connect")
def supabase_connect(body: dict, user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected {url, service_key}.")
    try:
        return connect(uid, str(body.get("url") or ""), str(body.get("service_key") or ""))
    except SupabaseConnectError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.delete("/supabase/connect")
def supabase_disconnect(user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    return {"ok": disconnect(uid)}
