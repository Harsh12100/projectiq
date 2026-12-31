"""ProjectIQ FastAPI application — production entrypoint.

Production behaviour (ENVIRONMENT=production):
  * OpenAPI docs (/docs, /redoc, /openapi.json) are disabled
  * CORS restricted to ALLOWED_ORIGINS
  * security headers on every response
  * X-Request-ID attached for support/debugging
"""
from __future__ import annotations

import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .core.config import get_settings
from .core.security import check_rate_limit
from .api.routes import analyze, bullets, dashboard, github, metrics, projects, supabase
from .api.routes import settings as settings_routes
from .api.routes import eval as eval_routes

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("projectiq")

settings = get_settings()

app_params: dict = {}
if settings.is_production:
    # hide API internals from end users
    app_params.update(docs_url=None, redoc_url=None, openapi_url=None)

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Universal Project Metrics & Achievement Intelligence — evidence-backed, never fabricated.",
    **app_params,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list or ["*"] if not settings.is_production else settings.cors_origin_list,
    allow_credentials=bool(settings.cors_origin_list),
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


@app.middleware("http")
async def observability_and_limits(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    # mutation rate limiting (per IP, per route group)
    ip = request.client.host if request.client else "unknown"
    if request.url.path.startswith(settings.api_prefix) and request.method in ("POST", "PATCH", "DELETE"):
        if not check_rate_limit(f"{ip}:{request.url.path.rsplit('/', 1)[0]}"):
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests — please wait a minute and try again."},
                headers={**SECURITY_HEADERS, "X-Request-ID": request_id},
            )
    started = time.time()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("unhandled error [%s] %s %s", request_id, request.method, request.url.path)
        response = JSONResponse(
            status_code=500,
            content={"detail": "Something went wrong on our side — please try again. If it persists, reference this request."},
        )
    elapsed = (time.time() - started) * 1000
    if request.url.path.startswith(settings.api_prefix):
        logger.info("%s %s -> %s (%.1fms) [%s]", request.method, request.url.path, response.status_code, elapsed, request_id)
    for k, v in SECURITY_HEADERS.items():
        response.headers[k] = v
    response.headers["X-Request-ID"] = request_id
    return response


app.include_router(analyze.router, prefix=settings.api_prefix)
app.include_router(projects.router, prefix=settings.api_prefix)
app.include_router(metrics.router, prefix=settings.api_prefix)
app.include_router(bullets.router, prefix=settings.api_prefix)
app.include_router(eval_routes.router, prefix=settings.api_prefix)
app.include_router(github.router, prefix=settings.api_prefix)
app.include_router(supabase.router, prefix=settings.api_prefix)
app.include_router(dashboard.router, prefix=settings.api_prefix)
app.include_router(settings_routes.router, prefix=settings.api_prefix)


def _production_safety_checks() -> None:
    """Fail fast on unsafe production configuration (deploy readiness).

    A misconfigured production deploy must refuse to start rather than run
    with weak token storage or broken auth. Development is unaffected.
    """
    if not settings.is_production:
        return
    problems: list[str] = []
    if not settings.token_encryption_key:
        problems.append(
            "TOKEN_ENCRYPTION_KEY is not set — GitHub/Supabase credentials would be stored with weak "
            "obfuscation. Generate: python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
        )
    if not settings.auth_enabled:
        problems.append(
            "Auth is disabled (no Supabase credentials) — production requires real authentication. "
            "Set SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY (+ JWT secret or JWKS)."
        )
    if not settings.cors_origin_list:
        problems.append(
            "ALLOWED_ORIGINS is empty — browsers on other origins will be blocked. "
            "Set it to your frontend origin, e.g. https://app.example.com"
        )
    if problems:
        raise RuntimeError(
            "Production configuration is not safe to start:\n  - " + "\n  - ".join(problems)
        )


_production_safety_checks()


@app.get("/health")
def health():
    return {
        "status": "ok",
        "version": app.version,
        "demo_mode": settings.demo_mode,
        "auth_required": settings.auth_enabled,
        "llm_enabled": bool(settings.llm_api_key),
    }
