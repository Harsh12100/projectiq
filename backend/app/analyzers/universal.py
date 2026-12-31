"""Universal metrics — measured for EVERY project regardless of category.

Everything here is computed from the committed files themselves: dependency
manifests, test-to-code ratio, documentation, CI pipelines, config hygiene,
type-hint coverage, comment density, TODO debt. All automatically_detected
(counts of real artifacts) — no estimation, no fabrication. This is what
makes every project produce numbers, not just ML repos with datasets.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .base import AnalysisContext, MetricBuilder
from ..models.schemas import VerificationStatus

# dependency manifests: file -> ecosystem
_MANIFESTS = {
    "requirements.txt": "Python", "pyproject.toml": "Python", "Pipfile": "Python",
    "package.json": "Node.js", "yarn.lock": "Node.js", "pnpm-lock.yaml": "Node.js",
    "pom.xml": "Java", "build.gradle": "Java", "Gemfile": "Ruby",
    "go.mod": "Go", "Cargo.toml": "Rust", "composer.json": "PHP",
    "pubspec.yaml": "Dart/Flutter", "Podfile": "iOS",
}

_CI_FILES = (".github/workflows", ".gitlab-ci.yml", ".circleci", "Jenkinsfile", ".travis.yml", "azure-pipelines.yml")

_TODO_RE = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b")


def _count_deps(name: str, content: str) -> int:
    """Count declared dependencies from a manifest (regex, no parsing deps)."""
    lines = [l.strip() for l in content.splitlines()]
    if name in ("requirements.txt",):
        return sum(1 for l in lines if l and not l.startswith(("#", "-", " ")) and ("==" in l or ">=" in l or "<=" in l or l == l.lower() and not l.startswith(("-r", "-e"))))
    if name == "package.json":
        blocks = re.findall(r'"(?:dependencies|devDependencies)"\s*:\s*\{([^}]*)\}', content, re.S)
        return sum(len(re.findall(r'"[^"]+"\s*:', b)) for b in blocks)
    if name in ("pom.xml", "build.gradle", "Cargo.toml", "composer.json"):
        kw = {"pom.xml": r"<dependency>", "build.gradle": r"implementation\s|api\s|compile\s", "Cargo.toml": r"^\[dependencies\]\s*$|\w+\s*=\s*\"", "composer.json": r'"require"|"require-dev"'}
        return len(re.findall(kw[name], content, re.M))
    # generic: count non-comment, non-empty lines that look like declarations
    return sum(1 for l in lines if l and not l.startswith("#") and not l.startswith("//"))


def run_universal_metrics(ctx: AnalysisContext, mb) -> dict[str, Any]:
    """Add category-independent measured metrics. Returns summary facts."""
    files = ctx.files
    code_exts = {".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".kt", ".go", ".rb", ".php", ".c", ".cpp", ".cs", ".dart", ".vue"}

    # --- dependencies (from real manifests) ---
    deps_total, dep_sources = 0, []
    for f in files:
        base = Path(f.path).name
        if base in _MANIFESTS:
            n = _count_deps(base, f.content)
            if n:
                deps_total += n
                dep_sources.append(f"{base} ({n})")
    if deps_total:
        mb.add(
            "Declared dependencies", float(deps_total), "packages", "engineering",
            f"Counted dependency declarations across manifests: {', '.join(dep_sources)}.",
            "manifest scan", VerificationStatus.automatically_detected,
            "Re-run analysis; count changes only when manifests change.",
        )

    # --- test-to-code ratio ---
    code_loc, test_loc = 0, 0
    for f in files:
        if f.ext in code_exts:
            loc = len([l for l in f.content.splitlines() if l.strip()])
            p = f.path.lower()
            if "test" in Path(f.path).stem.lower() or "/tests/" in f.path.lower() or p.startswith("tests/") or "__tests__" in p or "spec" in Path(f.path).stem.lower():
                test_loc += loc
            else:
                code_loc += loc
    if code_loc > 0:
        ratio = round(test_loc / code_loc, 4)
        mb.add(
            "Test-to-code ratio", ratio, "ratio", "engineering",
            f"Lines in test files ({test_loc}) divided by lines in non-test code ({code_loc}). "
            "Static ratio — real coverage requires executing the suite (not done here).",
            "static file scan", VerificationStatus.automatically_detected,
            "Re-run analysis on the same codebase.",
        )

    # --- documentation (README depth) ---
    readme = next((f for f in files if Path(f.path).name.lower().startswith("readme")), None)
    if readme:
        words = len(re.findall(r"\S+", readme.content))
        sections = len(re.findall(r"^#{1,3}\s+\S", readme.content, re.M))
        mb.add(
            "README documentation depth", float(words), "words", "engineering",
            f"Word count of {readme.path} across {sections} markdown headings. Measures onboarding material, not code quality.",
            f"file: {readme.path}", VerificationStatus.automatically_detected,
            "Re-run analysis; README edits change this.",
        )

    # --- CI/CD pipelines ---
    ci = 0
    for f in files:
        p = f.path.lower()
        if any(marker.rstrip("/").lower() in p for marker in _CI_FILES):
            ci += 1
    mb.add(
        "CI/CD pipeline files", float(ci), "files", "engineering",
        f"Detected {ci} continuous-integration configuration files (GitHub Actions, GitLab CI, CircleCI, Jenkins, Travis, Azure)."
        if ci else "No CI configuration files found in the archive (GitHub Actions, GitLab CI, CircleCI, Jenkins, Travis, Azure all checked).",
        "static file scan", VerificationStatus.automatically_detected,
        "Add .github/workflows/*.yml (or equivalent) and re-analyze.",
    )

    # --- config hygiene: env-var usage vs hardcoded URLs ---
    env_uses = sum(len(re.findall(r"os\.environ(?:\.get)?\[?\(|os\.getenv\(|process\.env\.", f.content)) for f in files)
    if env_uses:
        mb.add(
            "Environment-based configuration", float(env_uses), "sites", "engineering",
            f"Found {env_uses} os.environ/os.getenv/process.env reads — configuration lives outside code (12-factor signal).",
            "static file scan", VerificationStatus.automatically_detected,
            "Re-run analysis.",
        )

    # --- Python type-hint coverage ---
    py_files = [f for f in files if f.ext == ".py" and "test" not in Path(f.path).stem.lower()]
    defs = hints = 0
    for f in py_files:
        for line in f.content.splitlines():
            s = line.strip()
            if s.startswith("def ") or s.startswith("async def "):
                defs += 1
                # annotated if any parameter has `: type` or the signature has `-> ret`
                paren = s[s.find("("):s.rfind(")")] if "(" in s and ")" in s else ""
                if "->" in s or re.search(r":\s*[A-Za-z_\[\]\., \|]", paren):
                    hints += 1
    if defs >= 3:
        cov = round(hints / defs, 4)
        mb.add(
            "Type-hint coverage", cov, "ratio", "engineering",
            f"Fraction of the {defs} top-level Python function definitions carrying parameter/return annotations ({hints} of {defs}).",
            "static file scan", VerificationStatus.automatically_detected,
            "Annotate function signatures and re-analyze.",
        )

    # --- comment density ---
    comment_markers = {"py": "#", "js": "//", "ts": "//", "jsx": "//", "tsx": "//", "java": "//", "go": "//", "c": "//", "cpp": "//", "cs": "//", "rb": "#", "php": "//", "kt": "//", "dart": "//", "vue": "//"}
    total_lines = comment_lines = 0
    for f in files:
        marker = comment_markers.get(f.ext.lstrip("."))
        if not marker:
            continue
        for line in f.content.splitlines():
            s = line.strip()
            if s:
                total_lines += 1
                if s.startswith(marker) and not s.startswith(marker * 3):
                    comment_lines += 1
    if total_lines >= 50:
        density = round(comment_lines / total_lines, 4)
        mb.add(
            "Comment density", density, "ratio", "engineering",
            f"Comment lines ({comment_lines}) over non-blank code lines ({total_lines}) across supported languages.",
            "static file scan", VerificationStatus.automatically_detected,
            "Re-run analysis.",
        )

    # --- TODO/FIXME debt ---
    todos = sum(len(_TODO_RE.findall(f.content)) for f in files)
    mb.add(
        "TODO/FIXME markers", float(todos), "items", "engineering",
        f"Counted {todos} TODO/FIXME/HACK markers across all files."
        if todos else "No TODO/FIXME/HACK markers found in any file.",
        "static file scan", VerificationStatus.automatically_detected,
        "Re-run analysis.",
    )

    # --- tree shape ---
    depth = max((len(Path(f.path).parts) for f in files), default=0)
    dirs = len({str(Path(f.path).parent) for f in files})
    mb.add(
        "Project structure", float(dirs), "directories", "architecture",
        f"Code spans {dirs} directories, {depth} levels deep, across {len(files)} analyzed files.",
        "static file scan", VerificationStatus.automatically_detected,
        "Re-run analysis.",
    )

    return {
        "dependencies": deps_total,
        "test_ratio": (round(test_loc / code_loc, 4) if code_loc else None),
        "ci_files": ci,
        "todos": todos,
    }
