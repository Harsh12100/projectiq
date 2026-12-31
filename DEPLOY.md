# Deploying ProjectIQ

Three supported paths, cheapest → most control. In all of them the backend is
**never exposed publicly** — users only talk to the Next.js app (or nginx),
which proxies `/api/v1/*` internally.

## Deploy-readiness (enforced)

The backend now **refuses to start in production** unless all of these hold
(fail-fast with a clear error listing every problem):

- `TOKEN_ENCRYPTION_KEY` set (Fernet key) — stored credentials are really encrypted
- Supabase auth configured (`SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` + JWT secret/JWKS)
- `ALLOWED_ORIGINS` set to your frontend origin

Development (`ENVIRONMENT=development`) is unaffected — those checks skip.

---

## Path A — Vercel + Railway + Supabase (fastest, ~20 minutes)

**Supabase** (database + auth):
1. Create a project at [supabase.com](https://supabase.com).
2. SQL Editor → paste `supabase/schema.sql` → Run.
3. Settings → API: collect URL, `anon` key, `service_role` key, and **JWT Secret**.

**Railway** (backend):
1. New project → Deploy from GitHub → select the repo, **root directory `backend`**.
2. Variables:
   ```
   ENVIRONMENT=production
   SUPABASE_URL=...            SUPABASE_SERVICE_ROLE_KEY=...
   SUPABASE_JWT_SECRET=...     TOKEN_ENCRYPTION_KEY=<fernet key>
   GITHUB_PAT=...              LLM_API_KEY=...            (optional)
   WEB_CONCURRENCY=2
   ```
   Generate the fernet key:
   `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
3. Railway exposes the service internally; note the internal hostname.

**Vercel** (frontend):
1. Import the repo, **root directory `frontend`**.
2. Variables:
   ```
   NEXT_PUBLIC_SUPABASE_URL=...        NEXT_PUBLIC_SUPABASE_ANON_KEY=...
   BACKEND_INTERNAL_URL=https://<railway-internal-or-public-backend-url>
   ```
   (If the backend must be reachable from Vercel's build/edge, set Railway to
   public and put a strong rate limit on it — or keep both on one platform.)
3. Deploy. Add your domain in Vercel → Domains.

## Path B — Fly.io (backend) + Vercel (frontend)

1. `fly launch --dockerfile backend/Dockerfile` in `backend/` → set the same
   env vars via `fly secrets set`.
2. Frontend on Vercel as above with `BACKEND_INTERNAL_URL=https://<app>.fly.dev`.
3. Fly's built-in load balancer gives you multi-region scaling; scale with
   `fly scale count 2` (set `REDIS_URL` to a managed Redis so rate limits are
   shared across instances).

## Path C — Single VPS with Docker Compose (full control)

```bash
git clone <your-repo> && cd projectiq
cp .env.production.example .env   # fill in every value
docker compose up -d --build
# app on :80 — put Cloudflare/Caddy/certbot in front for TLS
docker compose --profile scale up -d   # optional: adds Redis
```

- Only **nginx** is exposed (80/443). Frontend and backend are internal.
- Scale the backend: `docker compose up -d --scale backend=3` (then set
  `REDIS_URL=redis://redis:6379` so rate limiting is shared).
- TLS: run `certbot` or put Cloudflare in front; see the commented HTTPS block
  in `nginx/nginx.conf`.

---

## Environment variable matrix

| Variable | Where | Required | Purpose |
|---|---|---|---|
| `NEXT_PUBLIC_SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_ANON_KEY` | frontend | prod | real auth (baked at build time) |
| `BACKEND_INTERNAL_URL` | frontend | prod | proxy target for `/api/v1` |
| `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` | backend | prod | Postgres persistence |
| `SUPABASE_JWT_SECRET` | backend | prod | verifies user JWTs → multi-user isolation |
| `TOKEN_ENCRYPTION_KEY` | backend | prod | encrypts stored GitHub tokens |
| `GITHUB_PAT` | backend | optional | private-repo analysis (read-only) |
| `GITHUB_CLIENT_ID/SECRET` | backend | optional | "Connect GitHub" OAuth |
| `LLM_API_KEY` / `LLM_MODEL` | backend | optional | narrative summaries |
| `ALLOWED_ORIGINS` | backend | prod | CORS list (blank = same-origin only) |
| `REDIS_URL` | backend | scale | shared rate limiting |
| `WEB_CONCURRENCY`, `MAX_CONCURRENT_ANALYSES` | backend | tune | capacity knobs |

## What production mode changes

- API docs (`/docs`, `/openapi.json`) are **disabled** — internals stay internal.
- Every data endpoint requires a valid Supabase JWT; all queries are scoped to
  the verified user (RLS as second layer).
- No synthetic seed data — users see only their own projects.
- Security headers + CSP on the app, `server_tokens off` on nginx,
  `X-Powered-By` removed.
- Analyses run on a bounded worker pool with hard timeouts; saturation returns
  a clean 503-style message, never a hang.

## Scaling notes

- **Vertical first**: `WEB_CONCURRENCY` (gunicorn workers) and
  `MAX_CONCURRENT_ANALYSES` cover most single-box growth.
- **Horizontal**: backend containers are stateless except `.data/uploads`
  (only needed for rerun — mount a shared volume or accept per-node files).
- **Rate limiting** becomes global with `REDIS_URL`.
- **Postgres**: Supabase handles pooling/scaling; metrics indexes exist for
  per-user query patterns.
- **Observability**: logs include request IDs; wire Sentry/Grafana at the
  `error.tsx` hook and the structured backend logger.
