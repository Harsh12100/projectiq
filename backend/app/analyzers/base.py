"""Analyzer base classes and the metric builder that enforces the honesty contract.

Every metric leaving an analyzer MUST carry: name, value (or explicit absence),
unit, methodology, source, timestamp, verification status, reproducibility.
`MetricBuilder.not_measured()` is the only way to represent "couldn't measure":
it records WHY instead of inventing a value.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import Any, Optional

from ..core.config import get_settings
from ..models.schemas import Metric, Project, VerificationStatus, new_id, now_iso


@dataclass
class FileNode:
    path: str
    content: str
    ext: str


@dataclass
class AnalysisContext:
    project: Project
    files: list[FileNode] = field(default_factory=list)
    detected: dict[str, Any] = field(default_factory=dict)  # detection results

    @property
    def paths(self) -> list[str]:
        return [f.path for f in self.files]

    def find_file(self, name_substring: str) -> Optional[FileNode]:
        for f in self.files:
            if name_substring.lower() in f.path.lower():
                return f
        return None


class MetricBuilder:
    """Constructs fully-evidenced metrics; prevents unverifiable values."""

    def __init__(self, analysis_id: str, project_id: str) -> None:
        self.analysis_id = analysis_id
        self.project_id = project_id
        self.metrics: list[Metric] = []

    def add(
        self,
        name: str,
        value: Optional[float],
        unit: Optional[str],
        category: str,
        methodology: str,
        source: Optional[str],
        verification: VerificationStatus,
        reproducibility: Optional[str] = None,
        value_text: Optional[str] = None,
    ) -> Metric:
        if value is None and value_text is None and verification != VerificationStatus.not_measured:
            # Guard: never emit a "measured-looking" metric without a value.
            verification = VerificationStatus.not_measured
        m = Metric(
            id=new_id("mt"),
            analysis_id=self.analysis_id,
            project_id=self.project_id,
            name=name,
            value=value,
            value_text=value_text,
            unit=unit,
            category=category,
            methodology=methodology,
            source=source,
            verification_status=verification,
            reproducibility=reproducibility,
            measured_at=now_iso(),
        )
        self.metrics.append(m)
        return m

    def not_measured(
        self, name: str, category: str, missing: str, reproducibility: Optional[str] = None
    ) -> Metric:
        """Explain what is missing instead of inventing a value."""
        return self.add(
            name=name,
            value=None,
            unit=None,
            category=category,
            methodology=f"Not measured. {missing}",
            source=None,
            verification=VerificationStatus.not_measured,
            reproducibility=reproducibility,
        )


class BaseAnalyzer:
    """Category analyzer contract. Subclasses implement `analyze` and may add
    summary fragments, metrics, and recommendations."""

    category = "other"
    name = "Generic analyzer"

    def analyze(self, ctx: AnalysisContext, mb: MetricBuilder) -> dict[str, Any]:
        return {"summary": {}, "recommendations": []}


def parse_python_ast(content: str) -> ast.Module | None:
    try:
        return ast.parse(content)
    except SyntaxError:
        return None
