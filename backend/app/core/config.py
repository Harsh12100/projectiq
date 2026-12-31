"""Application settings loaded from environment variables (see .env.example).

Modes:
  * Demo mode — no Supabase credentials: in-memory store, single shared
    workspace, clearly-labelled synthetic seed project. For local exploration.
  * Production mode — Supabase configured: JWT-verified multi-user access,
    Postgres persistence with RLS-backed isolation. API docs disabled.
"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "ProjectIQ API"
    environment: str = "development"  # development | production
    api_prefix: str = "/api/v1"

    # --- Supabase (presence => production persistence + auth) ---
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_service_role_key: str = ""  # accepted alias
    supabase_jwt_secret: str = ""  # verify user JWTs (Supabase Dashboard → API → JWT Secret)

    # --- GitHub ---
    github_app_client_id: str = ""
    github_client_secret: str = ""
    github_pat: str = ""  # read-only PAT for private-repo analysis

    # --- Encryption for stored GitHub tokens ---
    token_encryption_key: str = ""  # Fernet key (base64). Required in production.

    # --- LLM (optional; deterministic fallbacks used when absent) ---
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str = "https://api.openai.com/v1"

    # --- Rate limiting ---
    rate_limit_per_minute: int = 60
    redis_url: str = ""  # optional: multi-instance rate limiting

    # --- Server capacity ---
    web_concurrency: int = 2  # gunicorn workers
    max_concurrent_analyses: int = 4  # bounded thread pool
    analysis_timeout_seconds: int = 60

    # --- Sandbox / limits ---
    max_upload_mb: int = 200
    max_download_mb: int = 40
    max_files: int = 5000

    # --- Auto-eval (run the project's own evaluate.py during analysis) ---
    # "" = auto (enabled in development, disabled in production); or force on/off.
    auto_eval_enabled: str = ""
    auto_eval_timeout_seconds: int = 60
    max_file_size_kb: int = 1024
    max_total_extracted_mb: int = 400
    blocked_extensions: str = "exe,dll,so,dylib,bin,msi,bat,cmd,ps1,com,scr,vbs,jar"

    # --- CORS ---
    allowed_origins: str = ""  # comma-separated; empty => same-origin only (default safe)

    class Config:
        env_file = ".env"
        extra = "ignore"

    @property
    def blocked_extension_set(self) -> set[str]:
        return {e.strip().lower() for e in self.blocked_extensions.split(",") if e.strip()}

    @property
    def demo_mode(self) -> bool:
        """True when no Supabase credentials are configured."""
        return not (self.supabase_url and self.effective_service_key)

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def auto_eval_active(self) -> bool:
        """Auto-run the project's evaluate.py during analysis when enabled."""
        v = (self.auto_eval_enabled or "").strip().lower()
        if v in ("", "auto"):
            return not self.is_production
        return v in ("1", "true", "yes", "on")

    @property
    def auto_eval_timeout(self) -> int:
        return max(5, min(int(self.auto_eval_timeout_seconds or 60), 600))

    @property
    def auth_enabled(self) -> bool:
        """True once Supabase is configured (JWT secret or JWKS mode)."""
        return bool(self.supabase_jwt_secret) or not self.demo_mode

    @property
    def effective_service_key(self) -> str:
        return self.supabase_service_role_key or self.supabase_service_key

    @property
    def cors_origin_list(self) -> list[str]:
        if not self.allowed_origins.strip():
            return []
        return [o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


# Workspace-scoped storage root for uploads/extracts
DATA_DIR = Path(__file__).resolve().parents[3] / ".data"
UPLOADS_DIR = DATA_DIR / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

# Fixed workspace id used when auth is disabled (demo/anonymous mode)
ANONYMOUS_USER_ID = "00000000-0000-0000-0000-000000000000"
