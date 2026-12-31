"""Pydantic schemas — mirror frontend/lib/types.ts exactly."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class ProjectCategory(str, Enum):
    ml = "ml"
    dl = "dl"
    genai = "genai"
    nlp = "nlp"
    cv = "cv"
    data_science = "data_science"
    backend = "backend"
    fullstack = "fullstack"
    frontend = "frontend"
    data_engineering = "data_engineering"
    mobile = "mobile"
    other = "other"


class SourceType(str, Enum):
    github = "github"
    zip = "zip"
    manual = "manual"


class AnalysisStatus(str, Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class VerificationStatus(str, Enum):
    automatically_detected = "automatically_detected"
    experimentally_measured = "experimentally_measured"
    user_provided = "user_provided"
    estimated = "estimated"
    not_measured = "not_measured"


class ApiEndpoint(BaseModel):
    method: str
    path: str
    file: str


class AnalysisSummary(BaseModel):
    id: str = Field(default_factory=lambda: new_id("an"))
    project_id: str
    status: AnalysisStatus = AnalysisStatus.completed
    detected_category: Optional[ProjectCategory] = None
    playbook_key: Optional[str] = None
    summary: dict[str, Any] = Field(default_factory=dict)
    code_quality: dict[str, Any] = Field(default_factory=dict)
    architecture: dict[str, Any] = Field(default_factory=dict)
    recommendations: list[str] = Field(default_factory=list)
    metrics: list["Metric"] = Field(default_factory=list)
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error_message: Optional[str] = None
    # Optional benchmark series (labelled synthetic for demo projects)
    latency_series: Optional[list[dict[str, float]]] = None
    throughput_series: Optional[list[dict[str, float]]] = None


class Metric(BaseModel):
    id: str = Field(default_factory=lambda: new_id("mt"))
    analysis_id: str
    project_id: str
    name: str
    value: Optional[float] = None
    value_text: Optional[str] = None
    unit: Optional[str] = None
    category: str = "general"
    methodology: str
    source: Optional[str] = None
    verification_status: VerificationStatus = VerificationStatus.not_measured
    reproducibility: Optional[str] = None
    measured_at: str = Field(default_factory=now_iso)


AnalysisSummary.model_rebuild()


class Project(BaseModel):
    id: str = Field(default_factory=lambda: new_id("pj"))
    name: str
    description: Optional[str] = None
    category: ProjectCategory = ProjectCategory.other
    source_type: SourceType = SourceType.manual
    github_url: Optional[str] = None
    tech_stack: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    frameworks: list[str] = Field(default_factory=list)
    is_synthetic: bool = False
    created_at: str = Field(default_factory=now_iso)
    updated_at: str = Field(default_factory=now_iso)
    latest_analysis: Optional[AnalysisSummary] = None
    metrics_count: Optional[int] = None
    bullets_count: Optional[int] = None


class ResumeBullet(BaseModel):
    id: str = Field(default_factory=lambda: new_id("bl"))
    project_id: str
    bullet_text: str
    variation_index: int = 0
    metrics_used: list[dict[str, Any]] = Field(default_factory=list)
    is_edited: bool = False
    created_at: str = Field(default_factory=now_iso)


class ActivityLog(BaseModel):
    id: str = Field(default_factory=lambda: new_id("ac"))
    action: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=now_iso)


class RepoInfo(BaseModel):
    id: int
    full_name: str
    name: str
    description: Optional[str] = None
    private: bool = False
    language: Optional[str] = None
    default_branch: str = "main"
    html_url: str
    updated_at: Optional[str] = None


# ------------------------- Requests -------------------------

class ManualAnalysisRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    category: str = "auto"  # "auto" or a ProjectCategory value
    stack: str = Field(default="", max_length=500)
    github_url: Optional[str] = None
    dataset_details: Optional[str] = None
    code_files: Optional[list[dict[str, str]]] = None  # [{path, content}]


class BulletPatch(BaseModel):
    bullet_text: str = Field(min_length=1, max_length=2000)


class BenchmarkRequest(BaseModel):
    benchmark_type: str = "latency"  # latency | throughput


class ProfilePatch(BaseModel):
    full_name: Optional[str] = None
    headline: Optional[str] = None


class DashboardStats(BaseModel):
    total_projects: int = 0
    total_metrics: int = 0
    total_bullets: int = 0
    category_distribution: list[dict[str, Any]] = Field(default_factory=list)
    recent_projects: list[Project] = Field(default_factory=list)
    recent_activity: list[ActivityLog] = Field(default_factory=list)
