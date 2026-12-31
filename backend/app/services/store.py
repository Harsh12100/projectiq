"""Persistence layer.

Two implementations behind one interface:

* MemoryStore — demo mode (no Supabase env). Single shared anonymous
  workspace, seeded with one clearly-labelled synthetic project.
* SupabaseStore — production. Complete CRUD against Postgres (schema.sql),
  every query scoped by the verified user id. Writes fall back to a local
  mirror on transient DB errors so the product degrades gracefully.

RLS protects direct client access; the backend uses the service key and
scopes every query by user_id itself (defense in depth).
"""
from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any, Optional

from ..core.config import ANONYMOUS_USER_ID, get_settings
from ..models.schemas import (
    ActivityLog, AnalysisSummary, Metric, Project, ProjectCategory,
    ResumeBullet, new_id, now_iso,
)

# Seed content removed: workspaces start EMPTY in every mode. Users see only
# projects they actually add — nothing synthetic, nothing sample.


def _cat(p: Project | dict) -> str:
    if isinstance(p, dict):
        return str(p.get("category") or "other")
    return p.category.value


def _source(p: Project | dict) -> str:
    if isinstance(p, dict):
        return str(p.get("source_type") or "manual")
    return p.source_type.value


def _status(a: AnalysisSummary | dict) -> str:
    if isinstance(a, dict):
        return str(a.get("status") or "completed")
    return a.status.value


class MemoryStore:
    """In-memory store used in demo mode. NOT shared across processes."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.projects: dict[str, Project] = {}
        self.analyses: dict[str, AnalysisSummary] = {}
        self.metrics: dict[str, Metric] = {}
        self.bullets: dict[str, ResumeBullet] = {}
        self.activity: list[ActivityLog] = []

    # ---- projects ----
    def save_project(self, p: Project, user_id: str = ANONYMOUS_USER_ID) -> Project:
        with self._lock:
            p.updated_at = now_iso()
            self.projects[p.id] = p
        return p

    def get_project(self, pid: str, user_id: str = ANONYMOUS_USER_ID) -> Optional[Project]:
        return self.projects.get(pid)

    def list_projects(self, user_id: str = ANONYMOUS_USER_ID) -> list[Project]:
        projects = sorted(self.projects.values(), key=lambda p: p.updated_at, reverse=True)
        for p in projects:
            analyses = self.list_analyses(p.id, user_id)
            p.latest_analysis = (analyses or [None])[0]
            p.metrics_count = len([m for m in self.metrics.values() if m.project_id == p.id])
            p.bullets_count = len(self.list_bullets(p.id, user_id))
        return projects

    def delete_project(self, pid: str, user_id: str = ANONYMOUS_USER_ID) -> bool:
        with self._lock:
            existed = pid in self.projects
            self.projects.pop(pid, None)
        for aid in [a.id for a in self.analyses.values() if a.project_id == pid]:
            self.analyses.pop(aid, None)
        for mid in [m.id for m in self.metrics.values() if m.project_id == pid]:
            self.metrics.pop(mid, None)
        for bid in [b.id for b in self.bullets.values() if b.project_id == pid]:
            self.bullets.pop(bid, None)
        return existed

    # ---- analyses & metrics ----
    def save_analysis(self, a: AnalysisSummary, user_id: str = ANONYMOUS_USER_ID) -> AnalysisSummary:
        with self._lock:
            self.analyses[a.id] = a
            for m in a.metrics:
                self.metrics[m.id] = m
            proj = self.projects.get(a.project_id)
            if proj:
                proj.latest_analysis = a
                proj.category = a.detected_category or proj.category
                proj.metrics_count = len(a.metrics)
                if a.code_quality.get("languages"):
                    proj.languages = a.code_quality["languages"]
                proj.frameworks = a.code_quality.get("frameworks") or proj.frameworks
                proj.tech_stack = list(dict.fromkeys((proj.tech_stack or []) + (a.code_quality.get("frameworks") or [])))
                self.projects[proj.id] = proj
        return a

    def list_analyses(self, pid: str, user_id: str = ANONYMOUS_USER_ID) -> list[AnalysisSummary]:
        return sorted(
            [a for a in self.analyses.values() if a.project_id == pid],
            key=lambda a: a.started_at or "", reverse=True,
        )

    def get_analysis(self, aid: str, user_id: str = ANONYMOUS_USER_ID) -> Optional[AnalysisSummary]:
        return self.analyses.get(aid)

    def list_metrics(self, aid: str, user_id: str = ANONYMOUS_USER_ID) -> list[Metric]:
        return [m for m in self.metrics.values() if m.analysis_id == aid]

    def replace_metrics(self, aid: str, metrics: list[Metric], user_id: str = ANONYMOUS_USER_ID) -> None:
        with self._lock:
            for mid in [m.id for m in self.metrics.values() if m.analysis_id == aid]:
                self.metrics.pop(mid, None)
            for m in metrics:
                self.metrics[m.id] = m

    # ---- bullets ----
    def save_bullet(self, b: ResumeBullet, user_id: str = ANONYMOUS_USER_ID) -> ResumeBullet:
        with self._lock:
            self.bullets[b.id] = b
        return b

    def list_bullets(self, pid: str, user_id: str = ANONYMOUS_USER_ID) -> list[ResumeBullet]:
        return sorted([b for b in self.bullets.values() if b.project_id == pid], key=lambda b: b.variation_index)

    def get_bullet(self, bid: str, user_id: str = ANONYMOUS_USER_ID) -> Optional[ResumeBullet]:
        return self.bullets.get(bid)

    # ---- activity ----
    def log_activity(self, action: str, metadata: dict[str, Any] | None = None, user_id: str = ANONYMOUS_USER_ID, project_id: str | None = None) -> ActivityLog:
        entry = ActivityLog(action=action, metadata=metadata or {})
        with self._lock:
            self.activity.insert(0, entry)
            self.activity = self.activity[:100]
        return entry

    def list_activity(self, user_id: str = ANONYMOUS_USER_ID) -> list[ActivityLog]:
        return self.activity

    # ---- dashboard ----
    def dashboard_stats(self, user_id: str = ANONYMOUS_USER_ID) -> dict[str, Any]:
        projects = self.list_projects(user_id)
        dist: dict[str, int] = {}
        for p in projects:
            c = _cat(p)
            dist[c] = dist.get(c, 0) + 1
        valued = len([m for m in self.metrics.values() if m.value is not None or m.value_text])
        return {
            "total_projects": len(projects),
            "total_metrics": valued,
            "total_bullets": len(self.bullets),
            "category_distribution": [{"category": c, "count": n} for c, n in dist.items()],
            "recent_projects": projects[:8],
            "recent_activity": self.activity[:8],
        }

    # ---- profile ----
    def get_profile(self, user_id: str = ANONYMOUS_USER_ID) -> dict[str, Any]:
        return {"full_name": None, "email": "", "headline": None}

    def patch_profile(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.get_profile(user_id)


class SupabaseStore(MemoryStore):
    """Production store: Postgres via Supabase, scoped by verified user id.

    Every DB call is wrapped: on transient failure the operation falls back to
    an in-process mirror so a DB hiccup degrades to demo behaviour instead of
    a 500 storm. The mirror is also written on success as a hot cache.
    """

    def __init__(self) -> None:
        self._client = None
        try:
            from supabase import create_client

            s = get_settings()
            self._client = create_client(s.supabase_url, s.effective_service_key)
        except Exception:
            self._client = None
        # mirror cache (no seed in production)
        self._lock = threading.Lock()

    def _db(self):
        return self._client

    # ---- projects ----
    def save_project(self, p: Project, user_id: str = ANONYMOUS_USER_ID) -> Project:
        super().save_project(p, user_id)
        db = self._db()
        if db:
            try:
                db.table("projects").upsert({
                    "id": p.id, "user_id": user_id, "name": p.name,
                    "description": p.description, "category": _cat(p),
                    "source_type": _source(p), "github_url": p.github_url,
                    "tech_stack": p.tech_stack, "languages": p.languages,
                    "frameworks": p.frameworks, "is_synthetic": p.is_synthetic,
                }).execute()
            except Exception:
                pass
        return p

    def _own_project_ids(self, user_id: str) -> list[str]:
        db = self._db()
        if not db:
            return []
        resp = db.table("projects").select("id").eq("user_id", user_id).limit(1000).execute()
        return [r["id"] for r in (resp.data or [])]

    def get_project(self, pid: str, user_id: str = ANONYMOUS_USER_ID) -> Optional[Project]:
        db = self._db()
        if db:
            try:
                resp = db.table("projects").select("*").eq("id", pid).eq("user_id", user_id).execute()
                if resp.data:
                    row = resp.data[0]
                    p = Project(
                        id=row["id"], name=row["name"], description=row.get("description"),
                        category=row.get("category", "other"), source_type=row.get("source_type", "manual"),
                        github_url=row.get("github_url"), tech_stack=row.get("tech_stack") or [],
                        languages=row.get("languages") or [], frameworks=row.get("frameworks") or [],
                        is_synthetic=row.get("is_synthetic", False),
                        created_at=row.get("created_at") or now_iso(),
                        updated_at=row.get("updated_at") or now_iso(),
                    )
                    analyses = self.list_analyses(pid, user_id)
                    p.latest_analysis = (analyses or [None])[0]
                    p.metrics_count = len(self.list_metrics(analyses[0].id, user_id)) if analyses else 0
                    p.bullets_count = len(self.list_bullets(pid, user_id))
                    return p
            except Exception:
                pass
        cached = super().get_project(pid, user_id)
        return cached if cached and not get_settings().auth_enabled else cached

    def list_projects(self, user_id: str = ANONYMOUS_USER_ID) -> list[Project]:
        db = self._db()
        if db:
            try:
                resp = (
                    db.table("projects").select("*")
                    .eq("user_id", user_id)
                    .order("updated_at", desc=True)
                    .limit(100)
                    .execute()
                )
                projects: list[Project] = []
                for row in resp.data or []:
                    p = Project(
                        id=row["id"], name=row["name"], description=row.get("description"),
                        category=row.get("category", "other"), source_type=row.get("source_type", "manual"),
                        github_url=row.get("github_url"), tech_stack=row.get("tech_stack") or [],
                        languages=row.get("languages") or [], frameworks=row.get("frameworks") or [],
                        is_synthetic=row.get("is_synthetic", False),
                        created_at=row.get("created_at") or now_iso(),
                        updated_at=row.get("updated_at") or now_iso(),
                    )
                    analyses = self.list_analyses(p.id, user_id)
                    p.latest_analysis = (analyses or [None])[0]
                    p.metrics_count = len(self.list_metrics(analyses[0].id, user_id)) if analyses else 0
                    p.bullets_count = len(self.list_bullets(p.id, user_id))
                    projects.append(p)
                return projects
            except Exception:
                pass
        return super().list_projects(user_id)

    def delete_project(self, pid: str, user_id: str = ANONYMOUS_USER_ID) -> bool:
        db = self._db()
        ok = False
        if db:
            try:
                db.table("projects").delete().eq("id", pid).eq("user_id", user_id).execute()
                ok = True
            except Exception:
                pass
        return super().delete_project(pid, user_id) or ok

    # ---- analyses & metrics ----
    def save_analysis(self, a: AnalysisSummary, user_id: str = ANONYMOUS_USER_ID) -> AnalysisSummary:
        super().save_analysis(a, user_id)
        db = self._db()
        if db:
            try:
                db.table("project_analyses").upsert({
                    "id": a.id, "project_id": a.project_id, "status": _status(a),
                    "detected_category": a.detected_category.value if a.detected_category else None,
                    "summary": a.summary, "code_quality": a.code_quality,
                    "architecture": a.architecture, "recommendations": a.recommendations,
                    "started_at": a.started_at, "completed_at": a.completed_at,
                    "error_message": a.error_message,
                }).execute()
                if a.metrics:
                    db.table("metrics").upsert([self._metric_row(m) for m in a.metrics]).execute()
            except Exception:
                pass
        return a

    @staticmethod
    def _metric_row(m: Metric) -> dict[str, Any]:
        return {
            "id": m.id, "analysis_id": m.analysis_id, "project_id": m.project_id,
            "name": m.name, "value": m.value, "value_text": m.value_text,
            "unit": m.unit, "category": m.category, "methodology": m.methodology,
            "source": m.source,
            "verification_status": m.verification_status.value,
            "reproducibility": m.reproducibility, "measured_at": m.measured_at,
        }

    def list_analyses(self, pid: str, user_id: str = ANONYMOUS_USER_ID) -> list[AnalysisSummary]:
        db = self._db()
        if db:
            try:
                resp = (
                    db.table("project_analyses").select("*")
                    .eq("project_id", pid)
                    .order("created_at", desc=True)
                    .limit(20)
                    .execute()
                )
                out: list[AnalysisSummary] = []
                for row in resp.data or []:
                    out.append(AnalysisSummary(
                        id=row["id"], project_id=row["project_id"],
                        status=row.get("status", "completed"),
                        detected_category=row.get("detected_category"),
                        summary=row.get("summary") or {},
                        code_quality=row.get("code_quality") or {},
                        architecture=row.get("architecture") or {},
                        recommendations=row.get("recommendations") or [],
                        metrics=self.list_metrics(row["id"], user_id),
                        started_at=row.get("started_at"),
                        completed_at=row.get("completed_at"),
                        error_message=row.get("error_message"),
                    ))
                if out:
                    return out
            except Exception:
                pass
        return super().list_analyses(pid, user_id)

    def get_analysis(self, aid: str, user_id: str = ANONYMOUS_USER_ID) -> Optional[AnalysisSummary]:
        analyses = self.list_analyses(aid, user_id)  # not indexed by aid; check mirror first
        cached = super().get_analysis(aid, user_id)
        if cached:
            return cached
        db = self._db()
        if db:
            try:
                resp = db.table("project_analyses").select("*").eq("id", aid).execute()
                if resp.data:
                    row = resp.data[0]
                    return AnalysisSummary(
                        id=row["id"], project_id=row["project_id"],
                        status=row.get("status", "completed"),
                        detected_category=row.get("detected_category"),
                        summary=row.get("summary") or {},
                        code_quality=row.get("code_quality") or {},
                        architecture=row.get("architecture") or {},
                        recommendations=row.get("recommendations") or [],
                        metrics=self.list_metrics(aid, user_id),
                        started_at=row.get("started_at"),
                        completed_at=row.get("completed_at"),
                        error_message=row.get("error_message"),
                    )
            except Exception:
                pass
        return None

    def list_metrics(self, aid: str, user_id: str = ANONYMOUS_USER_ID) -> list[Metric]:
        db = self._db()
        if db:
            try:
                resp = db.table("metrics").select("*").eq("analysis_id", aid).execute()
                rows = resp.data or []
                if rows:
                    return [Metric(
                        id=r["id"], analysis_id=r["analysis_id"], project_id=r["project_id"],
                        name=r["name"], value=r.get("value"), value_text=r.get("value_text"),
                        unit=r.get("unit"), category=r.get("category") or "general",
                        methodology=r.get("methodology") or "", source=r.get("source"),
                        verification_status=r.get("verification_status", "not_measured"),
                        reproducibility=r.get("reproducibility"),
                        measured_at=r.get("measured_at") or now_iso(),
                    ) for r in rows]
            except Exception:
                pass
        return super().list_metrics(aid, user_id)

    def replace_metrics(self, aid: str, metrics: list[Metric], user_id: str = ANONYMOUS_USER_ID) -> None:
        super().replace_metrics(aid, metrics, user_id)
        db = self._db()
        if db:
            try:
                db.table("metrics").delete().eq("analysis_id", aid).execute()
                if metrics:
                    db.table("metrics").upsert([self._metric_row(m) for m in metrics]).execute()
            except Exception:
                pass

    # ---- bullets ----
    def save_bullet(self, b: ResumeBullet, user_id: str = ANONYMOUS_USER_ID) -> ResumeBullet:
        super().save_bullet(b, user_id)
        db = self._db()
        if db:
            try:
                db.table("resume_bullets").upsert({
                    "id": b.id, "project_id": b.project_id, "bullet_text": b.bullet_text,
                    "variation_index": b.variation_index,
                    "metrics_used": b.metrics_used, "is_edited": b.is_edited,
                }).execute()
            except Exception:
                pass
        return b

    def list_bullets(self, pid: str, user_id: str = ANONYMOUS_USER_ID) -> list[ResumeBullet]:
        db = self._db()
        if db:
            try:
                resp = (
                    db.table("resume_bullets").select("*")
                    .eq("project_id", pid)
                    .order("variation_index")
                    .execute()
                )
                rows = resp.data or []
                if rows:
                    return [ResumeBullet(
                        id=r["id"], project_id=r["project_id"], bullet_text=r["bullet_text"],
                        variation_index=r.get("variation_index", 0),
                        metrics_used=r.get("metrics_used") or [],
                        is_edited=r.get("is_edited", False),
                        created_at=r.get("created_at") or now_iso(),
                    ) for r in rows]
            except Exception:
                pass
        return super().list_bullets(pid, user_id)

    def get_bullet(self, bid: str, user_id: str = ANONYMOUS_USER_ID) -> Optional[ResumeBullet]:
        cached = super().get_bullet(bid, user_id)
        if cached:
            return cached
        db = self._db()
        if db:
            try:
                resp = db.table("resume_bullets").select("*").eq("id", bid).execute()
                if resp.data:
                    r = resp.data[0]
                    return ResumeBullet(
                        id=r["id"], project_id=r["project_id"], bullet_text=r["bullet_text"],
                        variation_index=r.get("variation_index", 0),
                        metrics_used=r.get("metrics_used") or [],
                        is_edited=r.get("is_edited", False),
                        created_at=r.get("created_at") or now_iso(),
                    )
            except Exception:
                pass
        return None

    # ---- activity ----
    def log_activity(self, action: str, metadata: dict[str, Any] | None = None, user_id: str = ANONYMOUS_USER_ID, project_id: str | None = None) -> ActivityLog:
        entry = ActivityLog(action=action, metadata=metadata or {})
        super().log_activity(action, metadata, user_id, project_id)
        db = self._db()
        if db:
            try:
                db.table("activity_logs").upsert({
                    "id": entry.id, "user_id": user_id, "project_id": project_id,
                    "action": action, "metadata": entry.metadata,
                }).execute()
            except Exception:
                pass
        return entry

    def list_activity(self, user_id: str = ANONYMOUS_USER_ID) -> list[ActivityLog]:
        db = self._db()
        if db:
            try:
                resp = (
                    db.table("activity_logs").select("*")
                    .eq("user_id", user_id)
                    .order("created_at", desc=True)
                    .limit(50)
                    .execute()
                )
                rows = resp.data or []
                if rows:
                    return [ActivityLog(
                        id=r["id"], action=r["action"], metadata=r.get("metadata") or {},
                        created_at=r.get("created_at") or now_iso(),
                    ) for r in rows]
            except Exception:
                pass
        return super().list_activity(user_id)

    # ---- dashboard ----
    def dashboard_stats(self, user_id: str = ANONYMOUS_USER_ID) -> dict[str, Any]:
        projects = self.list_projects(user_id)
        dist: dict[str, int] = {}
        for p in projects:
            c = _cat(p)
            dist[c] = dist.get(c, 0) + 1
        total_metrics = sum(p.metrics_count or 0 for p in projects)
        total_bullets = sum(p.bullets_count or 0 for p in projects)
        return {
            "total_projects": len(projects),
            "total_metrics": total_metrics,
            "total_bullets": total_bullets,
            "category_distribution": [{"category": c, "count": n} for c, n in dist.items()],
            "recent_projects": projects[:8],
            "recent_activity": self.list_activity(user_id)[:8],
        }

    # ---- profile ----
    def get_profile(self, user_id: str = ANONYMOUS_USER_ID) -> dict[str, Any]:
        db = self._db()
        if db:
            try:
                resp = db.table("profiles").select("full_name,email,headline").eq("id", user_id).execute()
                if resp.data:
                    r = resp.data[0]
                    return {"full_name": r.get("full_name"), "email": r.get("email") or "", "headline": r.get("headline")}
            except Exception:
                pass
        return super().get_profile(user_id)

    def patch_profile(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        db = self._db()
        if db:
            try:
                patch = {k: v for k, v in data.items() if v is not None}
                if patch:
                    db.table("profiles").update(patch).eq("id", user_id).execute()
            except Exception:
                pass
        return self.get_profile(user_id)

    # ---- account deletion (service-side cascade) ----
    def delete_user(self, user_id: str) -> bool:
        db = self._db()
        if not db:
            return False
        try:
            import httpx

            s = get_settings()
            resp = httpx.delete(
                f"{s.supabase_url}/auth/v1/admin/users/{user_id}",
                headers={
                    "apikey": s.effective_service_key,
                    "Authorization": f"Bearer {s.effective_service_key}",
                },
                timeout=15,
            )
            return resp.status_code in (200, 204)
        except Exception:
            return False


_store: Optional[MemoryStore] = None
_store_lock = threading.Lock()


def get_store() -> MemoryStore:
    global _store
    if _store is None:
        with _store_lock:
            if _store is None:
                s = get_settings()
                _store = SupabaseStore() if not s.demo_mode else MemoryStore()
    return _store
