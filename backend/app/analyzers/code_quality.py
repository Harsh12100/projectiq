"""Static code-quality analysis: LOC, complexity, maintainability, tests.

Python path uses the stdlib AST plus Radon (when importable) — both run on
source text only; nothing is executed. Non-Python languages get structural
facts (file counts, sizes) without pretending to have complexity numbers.
"""
from __future__ import annotations

import ast
import re
from typing import Any

from ..models.schemas import VerificationStatus
from .base import AnalysisContext, MetricBuilder, parse_python_ast


def _python_metrics(ctx: AnalysisContext) -> dict[str, Any]:
    """Parse all Python files; return loc/complexity/function stats."""
    total_loc = 0
    functions = 0
    complexity_values: list[int] = []

    def complexity_of(node: ast.AST) -> int:
        score = 1
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.For, ast.While, ast.Try, ast.ExceptHandler,
                                  ast.With, ast.BoolOp, ast.IfExp, ast.Assert)):
                score += 1
            elif isinstance(child, ast.comprehension):
                score += 1
        return score

    for f in ctx.files:
        if f.ext != ".py":
            continue
        loc = len([l for l in f.content.splitlines() if l.strip() and not l.strip().startswith("#")])
        total_loc += loc
        tree = parse_python_ast(f.content)
        if not tree:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions += 1
                complexity_values.append(complexity_of(node))

    return {
        "python_loc": total_loc,
        "functions": functions,
        "complexity_avg": round(sum(complexity_values) / len(complexity_values), 2) if complexity_values else None,
        "complexity_max": max(complexity_values) if complexity_values else None,
    }


def _radon_maintainability(ctx: AnalysisContext) -> float | None:
    try:
        from radon.metrics import mi_visit

        scores = []
        for f in ctx.files:
            if f.ext == ".py":
                try:
                    block = mi_visit(f.content, True)
                    scores.append(block)
                except Exception:
                    continue
        return round(sum(scores) / len(scores)) if scores else None
    except Exception:
        return None


def run_quality(ctx: AnalysisContext, mb: MetricBuilder, analysis_id: str) -> dict[str, Any]:
    files_analyzed = len(ctx.files)
    langs = ctx.detected.get("languages", [])
    total_loc = 0
    ext_loc: dict[str, int] = {}
    code_exts = {".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".kt", ".go", ".rb", ".php", ".c", ".cpp", ".cs", ".dart", ".vue"}
    for f in ctx.files:
        if f.ext in code_exts:
            loc = len([l for l in f.content.splitlines() if l.strip()])
            total_loc += loc
            ext_loc[f.ext] = ext_loc.get(f.ext, 0) + loc

    tests = ctx.detected.get("tests", {})
    py = _python_metrics(ctx)
    mi = _radon_maintainability(ctx)

    quality: dict[str, Any] = {
        "total_loc": total_loc,
        "files_analyzed": files_analyzed,
        "languages": langs,
        "frameworks": ctx.detected.get("frameworks", []),
        "test_coverage": None,  # measured only by executing the suite (sandbox runner, Phase 2)
        "complexity_avg": py["complexity_avg"],
        "maintainability_index": mi,
        "test_files": tests.get("count", 0),
        "has_tests": tests.get("count", 0) > 0,
        "functions": py["functions"],
        "loc_by_ext": ext_loc,
    }

    # Metrics (all evidenced)
    mb.add(
        "Lines of code", total_loc, "loc", "quality",
        f"Counted non-blank lines across {files_analyzed} text files with code extensions.",
        "static file scan", VerificationStatus.automatically_detected,
        "Re-run analysis on the same codebase.",
    )
    if py["complexity_avg"] is not None:
        mb.add(
            "Average cyclomatic complexity", py["complexity_avg"], "score", "quality",
            f"AST-based cyclomatic complexity averaged over {py['functions']} Python functions (Radon-compatible rule set).",
            "python AST", VerificationStatus.automatically_detected,
            "Re-run analysis; deterministic on the same source.",
        )
    if mi is not None:
        mb.add(
            "Maintainability index", mi, "/100", "quality",
            "Radon maintainability index averaged across Python modules.",
            "radon.metrics.mi_visit", VerificationStatus.automatically_detected,
            "pip install radon; run MI on the same files.",
        )
    mb.add(
        "Test files detected", tests.get("count", 0), "files", "quality",
        "Matched test naming conventions (test_*.py, *.test.tsx, *.spec.js, tests/ directories).",
        "static file scan", VerificationStatus.automatically_detected, None,
    )

    recommendations = []
    if tests.get("count", 0) == 0:
        recommendations.append("No test files detected — add unit tests so coverage and correctness can be measured.")
    if py["complexity_max"] is not None and py["complexity_max"] > 15:
        recommendations.append(f"Highest cyclomatic complexity is {py['complexity_max']} — consider refactoring the most complex functions.")
    if mi is not None and mi < 65:
        recommendations.append("Maintainability index below 65 — look at long modules and duplicated logic.")
    if not any(f.path.lower().endswith("readme.md") for f in ctx.files):
        recommendations.append("No README found — documenting setup and results makes measurements reproducible for reviewers.")

    return {"quality": quality, "recommendations": recommendations}
