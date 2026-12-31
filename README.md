# ProjectIQ — Universal Project Metrics & Achievement Intelligence Platform

> **Tagline:** Turn your projects into measurable achievements.

ProjectIQ helps students, freshers, developers, AI/ML engineers, and independent builders discover **measurable, evidence-backed achievements** from their software projects. Connect GitHub, upload a ZIP, or describe a project — ProjectIQ analyzes the codebase, detects the category, extracts real metrics (never fabricated), and generates resume-ready bullet points.

![Stack](https://img.shields.io/badge/Frontend-Next.js%2014%20%2B%20TypeScript-black) ![Backend](https://img.shields.io/badge/Backend-FastAPI%20%2B%20Python-blue) ![DB](https://img.shields.io/badge/DB-Supabase%20%2B%20PostgreSQL-green)

---

## ✨ Features (MVP — Phase 1)

- **Auth:** Email/password + Google (Supabase Auth ready, local demo mode included)
- **Dashboard:** Total projects, verified metrics, resume bullets, category distribution, recent activity
- **Add Project:** GitHub OAuth, ZIP upload (safe extraction), Manual details
- **Universal Detection Engine:** 12 categories — ML, DL, GenAI/RAG, NLP, CV, Data Science, Backend/API, Full-Stack, Frontend, Data Engineering, Mobile, Other
- **Metrics Engine:** Real AST-based analysis. Every metric has name, value, unit, methodology, source, timestamp, verification status. **Never fabricates.**
- **Metrics Dashboard:** Recharts visualizations, evidence drawer per metric
- **Resume Bullet Generator:** 3–5 variations, strong verbs, ATS-friendly, edit/copy/PDF export (print)
- **Project History & Comparison:** Rerun analysis, version comparison
- **Settings:** Profile, GitHub connection, privacy, delete project/account

## 🏗️ Architecture

```
projectiq/
├── frontend/          # Next.js 14 (App Router) + TypeScript + Tailwind + shadcn/ui + Recharts
│   ├── app/           # Landing, Auth, Dashboard, Add Project, Analysis, Metrics, Resume, History, Settings
│   ├── components/    # UI primitives (shadcn-style), layout, charts
│   └── lib/           # API client, auth, utils
├── backend/           # FastAPI + Python analyzers (AST, Radon, sklearn, pandas)
│   ├── app/
│   │   ├── analyzers/ # Modular: base + detection + 9 category analyzers
│   │   ├── api/routes/# Auth, Projects, Analysis, Metrics, Resume
│   │   ├── services/  # GitHub, ZIP handler, Sandbox, LLM
│   │   └── core/      # Config, security
│   └── tests/
├── supabase/
│   └── schema.sql     # PostgreSQL tables + RLS policies
├── docker-compose.yml
└── .env.example
```

### Tech Stack

| Layer | Tech |
|-------|------|
| Frontend | Next.js 14, TypeScript, Tailwind CSS, shadcn/ui, Recharts |
| Backend | Python 3.11+, FastAPI, Pydantic v2, BackgroundTasks |
| DB/Auth | Supabase (PostgreSQL + Auth + Storage) |
| Analysis | Python AST, Radon, Pytest, scikit-learn, pandas, NumPy, Locust |
| AI | LLM API (structured outputs) for summaries & resume bullets |
| Infra | Docker, GitHub API, sandboxed execution |

## 🚀 Quick Start

### 1. Frontend (runs immediately — demo mode)

```bash
cd frontend
npm install
npm run dev          # http://localhost:3000
```

Demo mode: Auth uses localStorage. Sample projects are **clearly labeled synthetic**. No real metrics are fabricated — the analyzer extracts real values from uploaded code (file counts, LOC, languages, frameworks) and marks ML/API metrics as `not_measured` with explanations when data is missing.

### 2. Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# Docs: http://localhost:8000/docs
```

Test the analyzer directly:

```bash
python -m pytest tests/ -v
# Or: curl -X POST http://localhost:8000/api/v1/analyze -F "files=@project.zip"
```

### 3. Supabase (production)

1. Create a project at [supabase.com](https://supabase.com)
2. Run `supabase/schema.sql` in SQL Editor
3. Copy `.env.example` → `.env.local` (frontend) and `backend/.env`
4. Set `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`

### 4. Docker

```bash
docker compose up --build
# Frontend: :3000  Backend: :8000
```

## 🔒 Security

- Sandboxed execution (CPU/memory/timeout/network limits) — never run untrusted code on main server
- Safe ZIP extraction (path traversal protection, size limits)
- Secret/credential detection (regex for API keys, tokens)
- GitHub token encryption (Fernet)
- RLS on all tables, rate limiting, input validation (Pydantic)
- Private repo contents never sent to LLM without explicit consent

## 📊 Metric Verification Levels

| Status | Meaning |
|--------|---------|
| `automatically_detected` | Extracted from code structure (LOC, languages, frameworks) |
| `experimentally_measured` | Produced by running tests/benchmarks in sandbox |
| `user_provided` | Entered by user (e.g., dataset size) — **not** labeled verified |
| `estimated` | Inferred — clearly labeled, never presented as verified |
| `not_measured` | Missing data — explanation provided instead of invented value |

## 🗺️ Roadmap

- **Phase 1 (MVP):** Auth, Dashboard, GitHub, ZIP, Detection, ML/Backend/Web analyzers, Metrics UI, Resume Generator ✅
- **Phase 2:** GenAI/RAG, DL, CV analyzers, Benchmark execution, Comparison, PDF export
- **Phase 3:** More categories, Team workspaces, Public reports, Billing, Advanced analytics

## 📄 Docs

- [Architecture](docs/ARCHITECTURE.md)
- [API Reference](docs/API.md)
- [Database Schema](docs/DATABASE.md)
- [Analyzer Guide](docs/ANALYZERS.md)

---

Built for builders who want proof, not promises.

---

## Analyze your own GitHub repository

Public repos need zero configuration: **Add Project → GitHub → enter `owner/repo`**.
The backend downloads the default branch, runs the detection + analysis pipeline on the
real code, and reports honest metrics (static facts measured; runtime values explained as
not_measured until the Phase 2 benchmark runner).

For private repositories add a fine-grained token (Contents: Read-only) to `backend/.env`:
`GITHUB_PAT=github_pat_...` — see `docs/SETUP.md` for the full walkthrough.

---

## Production deployment

ProjectIQ ships production-ready: **Dockerfiles** (multi-stage, non-root, healthchecks),
an **nginx reverse proxy** (the only publicly exposed service — backend never faces the
internet), a production **docker-compose**, and JWT-verified **multi-user isolation**.

```bash
cp .env.production.example .env   # fill in Supabase + secrets
docker compose up -d --build      # app on :80
```

What production mode changes: `/docs` and `/openapi.json` disabled, every data endpoint
requires a verified Supabase JWT (all queries user-scoped, RLS as second layer), no
synthetic seed data, security headers + CSP, Redis-optional shared rate limiting, bounded
analysis pool with hard timeouts, and full persistence to Supabase Postgres.

Step-by-step guides for Vercel + Railway + Supabase, Fly.io, and single-VPS compose are
in **`docs/DEPLOY.md`** — including the environment variable matrix and scaling notes.
