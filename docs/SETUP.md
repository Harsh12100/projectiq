# ProjectIQ — Setup Guide

## Run on your own machine

### 1. Get the code

Copy the `projectiq/` folder from this workspace (download it, or push it to your own Git remote).

### 2. Backend (Python 3.11+)

```bash
cd projectiq/backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# optional configuration
cp ../.env.example .env          # edit as needed (see below)

python -m uvicorn app.main:app --reload --port 8000
# → API docs at http://localhost:8000/docs
```

Without any env vars the backend runs in **demo mode** (in-memory store, clearly-labeled
synthetic seed project). That is enough to test ZIP upload and public GitHub repos.

### 3. Frontend (Node 18+)

```bash
cd projectiq/frontend
npm install
npm run dev
# → http://localhost:3000 (API proxied via rewrites to localhost:8000)
```

If your backend runs elsewhere, set `BACKEND_INTERNAL_URL` (server-side proxy target)
or `NEXT_PUBLIC_API_URL` (direct browser calls) in `frontend/.env.local`.

### 4. Database & auth (optional, production)

1. Create a project at supabase.com → copy the URL + service key.
2. In the Supabase SQL editor run `supabase/schema.sql` (9 tables, RLS, triggers).
3. Set in `backend/.env`:
   ```
   SUPABASE_URL=https://<ref>.supabase.co
   SUPABASE_SERVICE_KEY=<service-role-key>
   ```
4. Frontend Supabase Auth: set `NEXT_PUBLIC_SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_ANON_KEY`
   and replace the demo provider in `frontend/lib/auth.tsx` (swap points are marked).
   Without this, the demo email/password auth still works for exploring.

## GitHub integration

### Public repositories — nothing to configure

`Add Project → GitHub → enter owner/repo` works immediately. The backend downloads the
default-branch zipball from `api.github.com` unauthenticated (60 requests/hour rate limit)
and runs the full analysis pipeline on the actual code.

Verify in one command:

```bash
curl -X POST http://localhost:8000/api/v1/github/analyze \
  -H 'Content-Type: application/json' \
  -d '{"full_name": "pallets/flask"}' | python3 -m json.tool | head -50
```

You should get: detected category, languages, frameworks, real endpoints extracted from
route decorators, LOC/complexity/maintainability metrics — plus honest `not_measured`
entries with explanations for anything that needs runtime execution.

### Private repositories — read-only PAT

1. GitHub → Settings → Developer settings → **Fine-grained personal access tokens**.
2. Repository access: *Only select repositories* → pick the ones you want analyzed.
3. Permissions: **Contents: Read-only** (that is all ProjectIQ needs). No write scopes.
4. Set in `backend/.env`:
   ```
   GITHUB_PAT=github_pat_...
   ```
5. Restart the backend. `POST /api/v1/github/analyze` and the repository list now cover
   authorized private repos.

Never paste tokens into chat, tickets, or the frontend — the token lives only in the
backend environment (it is stored encrypted when the OAuth flow is used and
`TOKEN_ENCRYPTION_KEY` is set).

### Optional: full OAuth "Connect GitHub" flow

1. GitHub → Developer settings → **OAuth Apps** → New OAuth App.
2. Callback URL: `http://localhost:3000/api/auth/github/callback` (or your domain).
3. Set in `backend/.env`:
   ```
   GITHUB_CLIENT_ID=<client id>
   GITHUB_CLIENT_SECRET=<client secret>
   ```
4. `POST /api/v1/github/connect` with the OAuth code exchanges and encrypts the token.

### Optional: LLM narratives

Set `LLM_API_KEY` (and optionally `LLM_MODEL`, `LLM_BASE_URL`). The LLM only writes
narrative summaries over facts produced by the deterministic analyzers and is forbidden
from introducing numbers. Without a key, deterministic summaries are used — metrics are
unaffected either way.

## What "actually working" looks like

When you analyze a repo you should see, in the metrics dashboard:

- **automatically_detected** (sky badge): dataset row counts, LOC, complexity,
  maintainability index, endpoint counts, framework list — all reproducible static reads.
- **user_provided** (amber badge): numbers read from files *you* committed
  (e.g. `metrics.json`) — flagged, never presented as independently re-measured.
- **not_measured** (slate badge): latency, throughput, coverage, training time — each with
  an explanation of exactly what is missing (benchmark runner and test-suite execution
  ship in Phase 2). ProjectIQ never invents these values.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Frontend shows demo banner on dashboard | Backend not reachable — check port 8000 / `BACKEND_INTERNAL_URL` |
| `Repository not found` for a private repo | GITHUB_PAT missing or lacks Contents:read on that repo |
| `GitHub rate limit exceeded` | Unauthenticated limit hit (60/hr) — configure GITHUB_PAT |
| ZIP upload 413 | Archive exceeds 25 MB (`MAX_UPLOAD_MB`) |
| Rerun says files not retained | Manual-entry projects without pasted code have nothing to rerun |
