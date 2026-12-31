# ProjectIQ — Architecture

## System overview

```
┌─────────────────────┐        ┌──────────────────────────┐
│  Next.js frontend   │  /api/v1/* (rewritten)  │  FastAPI backend         │
│  TS · Tailwind      │ ───────────────────────▶│  Pydantic · analyzers    │
│  recharts · shadcn  │                         │  uvicorn :8000           │
└─────────────────────┘                         └────────────┬─────────────┘
                                                             │
                     ┌───────────────────────┐               │
                     │ Supabase (prod)       │◀──────────────┤
                     │ Postgres + RLS        │   optional    │
                     │ Auth · Storage        │               │
                     └───────────────────────┘               ▼
                                              ┌──────────────────────────┐
                                              │ .data/uploads/<pid>/     │
                                              │ sandboxed extraction dir │
                                              └──────────────────────────┘
```

- **Demo mode** (no Supabase env): the backend serves an in-memory store seeded
  with one clearly-labelled synthetic project; every response carries
  `demo: true` so the frontend shows the demo banner.
- **Prod mode**: `SUPABASE_URL` + `SUPABASE_SERVICE_KEY` switch persistence to
  Supabase Postgres (`supabase/schema.sql` — RLS on every table).

## Analysis pipeline (deterministic, honesty-first)

1. **Ingest** — ZIP safe-extraction (zip-slip/symlink/size/type guards) or
   manual code paste. Files are stored under `.data/uploads/<project_id>/`.
   **Uploaded code is never executed.**
2. **Detection** (`analyzers/detection.py`) — languages by extension,
   frameworks from dependency manifests + Python imports, databases from
   config/connection strings, test files, entry points, then confidence-scored
   classification into one of 12 categories.
3. **Code quality** (`analyzers/code_quality.py`) — LOC, AST cyclomatic
   complexity, Radon maintainability index, test inventory.
4. **Category analyzer** — Phase 1: `ml.py` (datasets via pandas,
   model artifacts, committed results files), `backend_api.py` (FastAPI/Flask/
   Express route extraction), `web.py` (JS stacks, bundle output, coverage
   artifacts). Phase 2 categories get honest `not_measured` placeholders.
5. **Narrative summary** — optional LLM (structured, facts-only) with a
   deterministic fallback; the LLM is never allowed to introduce numbers.
6. **Resume bullets** — deterministic templates over verified metrics only;
   every bullet cites the metrics it uses.

### The honesty contract (enforced in `analyzers/base.py`)

Every metric carries: name · value · unit · category · methodology · source ·
timestamp (`measured_at`) · `verification_status` · reproducibility.

`MetricBuilder` rejects any metric without a value that claims a measured
status; `not_measured()` is the *only* path for unmeasurable metrics and it
requires an explanation of what is missing. Verification levels:

| status | meaning |
|---|---|
| `automatically_detected` | computed statically from the code by ProjectIQ |
| `experimentally_measured` | produced by a ProjectIQ benchmark/test run |
| `user_provided` | read from user-committed artifacts — flagged, not re-measured |
| `estimated` | derived with documented assumptions |
| `not_measured` | cannot be measured — explanation of missing data |

## Security model

- Path-traversal-safe extraction; executable extensions skipped; per-file and
  total size caps; entry-count cap.
- Secret scanning on upload (AWS keys, private keys, generic API-key
  assignments, Slack/Stripe/Google tokens, JWTs) — categories reported, never
  values; surfaced as a recommendation to rotate.
- GitHub tokens encrypted (Fernet when `TOKEN_ENCRYPTION_KEY` set), read-only
  repo scope only; repo contents never sent to LLM providers without explicit
  user consent (`privacy.llm_consent`).
- In-memory sliding-window rate limiting per IP; global exception handler;
  CORS restricted per deployment.
- Phase 2 adds the sandboxed benchmark runner (CPU/mem/time limits, no
  network) for latency/throughput measurement.

## Layout map

```
backend/
  app/main.py               FastAPI app, middleware, routers
  app/core/                 config (env), security (rate limit, secrets, tokens)
  app/models/schemas.py     Pydantic schemas = frontend types
  app/analyzers/            base + detection + code_quality + ml + backend_api + web
  app/services/             analysis pipeline, zip, store, github, llm, sample_seed
  app/api/routes/           analyze, projects, metrics, bullets, github, dashboard, settings
  tests/                    19 tests incl. zip-slip and honesty-contract checks
frontend/
  app/                      9 routes (landing, auth×3, dashboard, add-project,
                            projects/[id]/metrics, projects/[id]/resume, history, settings)
  components/               ui/, charts/, layout/, project-card, demo-banner
  lib/                      api client, types, auth provider, data layer, utils, sample data
supabase/schema.sql         9 tables + RLS + triggers
```
