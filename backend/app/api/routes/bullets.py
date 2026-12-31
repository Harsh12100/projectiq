"""Resume bullet endpoints: generate, list, edit — owner-scoped."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ...core.auth import get_user_id, require_user
from ...models.schemas import BulletPatch, ResumeBullet
from ...services.llm import generate_bullets
from ...services.store import get_store

router = APIRouter(tags=["bullets"])


@router.post("/projects/{project_id}/bullets")
def generate_resume_bullets(project_id: str, body: dict | None = None, user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    store = get_store()
    p = store.get_project(project_id, uid)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found.")
    analyses = store.list_analyses(project_id, uid)
    if not analyses:
        raise HTTPException(status_code=409, detail="Analyze the project first — bullets are built from its recorded metrics.")

    analysis = analyses[0]
    metrics = store.list_metrics(analysis.id, uid) or analysis.metrics
    usable = [
        {
            "name": m.name,
            "value": m.value,
            "unit": m.unit,
            "category": m.category,
            "verification_status": m.verification_status.value,
        }
        for m in metrics
    ]
    variations = generate_bullets(p.name, p.description or "", p.category.value, usable)
    if not variations:
        raise HTTPException(status_code=422, detail="Not enough recorded metrics yet to build evidence-backed bullets.")

    created: list[ResumeBullet] = []
    for v in variations:
        b = ResumeBullet(
            project_id=project_id,
            bullet_text=v["bullet_text"],
            variation_index=v["variation_index"],
            metrics_used=v["metrics_used"],
        )
        created.append(store.save_bullet(b, uid))
    store.log_activity("bullet_generated", {"project": p.name, "count": len(created)}, user_id=uid, project_id=project_id)
    return {"bullets": created, "used_metrics": usable}


@router.get("/projects/{project_id}/bullets")
def list_bullets(project_id: str, user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    store = get_store()
    if not store.get_project(project_id, uid):
        raise HTTPException(status_code=404, detail="Project not found.")
    return {"bullets": store.list_bullets(project_id, uid)}


@router.patch("/bullets/{bullet_id}")
def patch_bullet(bullet_id: str, body: BulletPatch, user_id: str | None = Depends(get_user_id)):
    uid = require_user(user_id)
    store = get_store()
    b = store.get_bullet(bullet_id, uid)
    if not b:
        raise HTTPException(status_code=404, detail="Bullet not found.")
    b.bullet_text = body.bullet_text
    b.is_edited = True
    store.save_bullet(b, uid)
    store.log_activity("bullets_edited", {"project": b.project_id}, user_id=uid, project_id=b.project_id)
    return {"bullet": b}
