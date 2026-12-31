"""Backend / API analyzer: route extraction (FastAPI/Flask/Express),
endpoint inventory, test & load-test detection.

Latency/throughput/error-rate metrics are recorded as not_measured with a
clear explanation — Phase 2's benchmark runner produces measured values.
"""
from __future__ import annotations

import ast
import re
from typing import Any

from ..models.schemas import ApiEndpoint, VerificationStatus
from .base import AnalysisContext, MetricBuilder, parse_python_ast

FASTAPI_DECORATORS = re.compile(r"@(app|router|api|r)\.(get|post|put|patch|delete|head|options)\(\s*[\"']([^\"']+)[\"']", re.I)
FLASK_ROUTES = re.compile(r"@(app|bp|blueprint)\.route\(\s*[\"']([^\"']+)[\"'](?:.*methods\s*=\s*\[([^\]]*)\])?", re.I)
EXPRESS_ROUTES = re.compile(r"\b(?:app|router)\.(get|post|put|patch|delete|head|options)\(\s*[\"']([^\"']+)[\"']", re.I)
# matches ast.unparse(decorator) output: `app.get('/x')`, `router.route('/y', methods=['GET'])`
AST_DECORATOR_RE = re.compile(
    r"(?:app|router|api|bp|blueprint|r)\.(get|post|put|patch|delete|head|options|route)\(\s*[\"']([^\"']+)[\"']([^)]*)\)",
    re.I,
)


def extract_endpoints(ctx: AnalysisContext) -> list[ApiEndpoint]:
    endpoints: list[ApiEndpoint] = []

    def _add(method: str, path: str, file: str) -> None:
        endpoints.append(ApiEndpoint(method=method.upper(), path=path, file=file))

    for f in ctx.files:
        if f.ext == ".py":
            tree = parse_python_ast(f.content)
            if tree is not None:
                for node in ast_walk_functions(tree):
                    for dec in getattr(node, "decorator_list", []):
                        src = ast_dump(dec)
                        m = AST_DECORATOR_RE.search(src)
                        if not m:
                            continue
                        kind, path, rest = m.group(1).lower(), m.group(2), m.group(3)
                        if kind == "route":  # Flask
                            mm = re.search(r"methods\s*=\s*\[([^\]]*)\]", rest)
                            methods = [x.strip().strip("\"'") for x in mm.group(1).split(",")] if mm else ["GET"]
                            for meth in methods:
                                _add(meth, path, f.path)
                        else:  # FastAPI-style verb decorators
                            _add(kind, path, f.path)
            else:
                # regex fallback for files that failed AST parse
                for m in FASTAPI_DECORATORS.finditer(f.content):
                    _add(m.group(2), m.group(3), f.path)
                for m in FLASK_ROUTES.finditer(f.content):
                    methods = [x.strip().strip("\"'") for x in m.group(3).split(",")] if m.group(3) else ["GET"]
                    for meth in methods:
                        _add(meth, m.group(2), f.path)
        elif f.ext in (".js", ".ts"):
            for m in EXPRESS_ROUTES.finditer(f.content):
                _add(m.group(1), m.group(2), f.path)

    # dedupe
    seen = set()
    unique = []
    for e in endpoints:
        key = (e.method, e.path)
        if key not in seen:
            seen.add(key)
            unique.append(e)
    return unique[:60]


def ast_walk_functions(tree):
    for node in ast.walk(tree):
        if hasattr(node, "decorator_list"):
            yield node


def ast_dump(node) -> str:
    try:
        return ast.unparse(node)
    except Exception:
        return ""


def analyze_backend(ctx: AnalysisContext, mb: MetricBuilder) -> dict[str, Any]:
    endpoints = extract_endpoints(ctx)
    load_tests = [p for p in ctx.paths if "locustfile" in p.lower() or ("load_test" in p.lower() and p.endswith(".py"))]
    tests = ctx.detected.get("tests", {})

    if endpoints:
        mb.add(
            "API endpoints", float(len(endpoints)), "endpoints", "backend",
            "Static extraction of route decorators/registrations (FastAPI/Flask/Express).",
            "python AST + regex route scan", VerificationStatus.automatically_detected,
            "Re-run analysis; deterministic on the same source.",
        )
    else:
        mb.not_measured(
            "API endpoints", "backend",
            "No route decorators matched FastAPI/Flask/Express patterns. If this project uses another framework, "
            "its routes are not extracted yet (Phase 2 adds more extractors).",
        )

    mb.add(
        "Load-test scripts", float(len(load_tests)), "files", "backend",
        "Files matching locustfile*/load_test* naming conventions.",
        "static file scan", VerificationStatus.automatically_detected, None,
    )

    # Honest placeholders for runtime performance
    for label, missing, repro in [
        ("Average response time", "Requires executing the service and timing requests under load (benchmark runner, Phase 2). No runtime is started during static analysis.", "Run the service and a Locust scenario against it."),
        ("P95 latency", "Requires a load-test run; percentiles cannot be inferred from code.", "Run the benchmark runner (Phase 2) or your own Locust file."),
        ("P99 latency", "Requires a load-test run; percentiles cannot be inferred from code.", None),
        ("Requests per second (throughput)", "Requires a load-test run measuring sustained RPS.", None),
        ("Error rate", "Requires executed requests with status tracking under load.", None),
    ]:
        mb.not_measured(label, "backend", missing, repro)

    recs = []
    if endpoints and tests.get("count", 0) == 0:
        recs.append("API endpoints detected but no tests found — add request/response tests for every endpoint.")
    if endpoints and not load_tests:
        recs.append("Add a Locust scenario (locustfile.py) so latency and throughput can be measured by the benchmark runner.")
    if endpoints:
        recs.append("Document endpoint schemas (OpenAPI) to make endpoint metrics fully reproducible.")

    return {
        "summary": {"api_endpoints": [e.model_dump() for e in endpoints]},
        "recommendations": recs,
    }
