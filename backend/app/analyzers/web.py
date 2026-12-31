"""Full-stack / Frontend analyzer: JS framework detection, bundle size from
build output when committed, dependency counts.

Lighthouse scores and page-load metrics require a browser runtime (Phase 2)
and are recorded as not_measured with explanations, never estimated.
"""
from __future__ import annotations

import json
import re
from typing import Any

from ..models.schemas import VerificationStatus
from .base import AnalysisContext, MetricBuilder


def analyze_web(ctx: AnalysisContext, mb: MetricBuilder) -> dict[str, Any]:
    recommendations: list[str] = []
    pkg_file = next((f for f in ctx.files if f.path.rsplit("/", 1)[-1] == "package.json"), None)
    pkg: dict[str, Any] = {}
    if pkg_file:
        try:
            pkg = json.loads(pkg_file.content)
        except json.JSONDecodeError:
            pkg = {}

    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}

    mb.add(
        "NPM dependencies", float(len(deps)), "packages", "fullstack",
        "Counted dependencies + devDependencies from package.json.",
        "file: package.json", VerificationStatus.automatically_detected,
        "Parse package.json.",
    )

    # Bundle size — measured ONLY from committed build output (dist/ or .next/static or build/)
    bundle_bytes = 0
    bundle_files = 0
    for f in ctx.files:
        if f.ext == ".js" and re.search(r"(^|/)(dist|build|\.next/static)/", f.path):
            bundle_bytes += len(f.content.encode())
            bundle_files += 1
    if bundle_files:
        mb.add(
            "JS bundle size (committed build)", round(bundle_bytes / 1024, 1), "KB", "fullstack",
            f"Summed sizes of {bundle_files} JS assets under dist//build//.next/static in the archive.",
            "build output scan", VerificationStatus.automatically_detected,
            "Rebuild the project and re-upload; sizes match the committed build.",
        )
    else:
        mb.not_measured(
            "JS bundle size", "fullstack",
            "No committed build output (dist/, build/, .next/static) was found in the archive. "
            "Build the project and include the output, or connect CI, to measure real bundle size.",
        )

    # Test coverage — only from committed coverage-summary.json (jest/vitest --json)
    cov_file = next((f for f in ctx.files if f.path.endswith("coverage-summary.json")), None)
    if cov_file:
        try:
            data = json.loads(cov_file.content)
            pct = data.get("total", {}).get("lines", {}).get("pct")
            if pct is not None:
                mb.add(
                    "Test coverage (committed report)", float(pct), "%", "quality",
                    f"Lines coverage from committed coverage-summary.json ({cov_file['path']}). "
                    "User-provided: produced by your coverage run, not re-executed here.",
                    f"file: {cov_file['path']}", VerificationStatus.user_provided,
                    "Run npx jest --coverage and compare totals.lines.pct.",
                )
        except json.JSONDecodeError:
            pass
    else:
        mb.not_measured(
            "Test coverage", "quality",
            "Requires running the test suite with coverage in a sandbox runner (Phase 2). "
            "No committed coverage-summary.json was found.",
        )

    for label, missing in [
        ("Lighthouse performance", "Requires a headless browser runtime to load and score pages (Phase 2 benchmark runner)."),
        ("Page load time", "Requires fetching the running app; static analysis cannot time a browser page load."),
    ]:
        mb.not_measured(label, "fullstack", missing)

    has_tests = bool(deps.get("jest") or deps.get("vitest") or deps.get("@vue/test-utils") or deps.get("mocha")) or any(
        "test" in p for p in ctx.paths
    )
    if not has_tests:
        recommendations.append("No JS test framework detected — add Vitest/Jest tests to enable coverage measurement.")
    if pkg_file and "build" not in (pkg.get("scripts") or {}):
        recommendations.append("No build script in package.json — adding one enables bundle-size measurement.")
    if deps.get("next") and not deps.get("eslint"):
        recommendations.append("Next.js project without ESLint — add linting to catch issues before they reach production.")

    return {
        "summary": {
            "package_scripts": list((pkg.get("scripts") or {}).keys())[:10],
            "js_frameworks": [k for k in ("next", "react", "vue", "svelte", "angular", "vite") if k in deps],
        },
        "recommendations": recommendations,
    }
