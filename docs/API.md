# ProjectIQ API — v1

Base URL: `/api/v1` (proxied through Next.js at `/api/v1/*` in this deployment).
Interactive docs: `http://localhost:8000/docs` (OpenAPI).

## Analyze

| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/analyze` | multipart: `file` (.zip ≤25MB), `name?` | safe extraction → full pipeline; returns `{analysis, project, demo, extraction}` |
| POST | `/analyze/manual` | JSON `{name, description?, category?, stack?, github_url?, code_files?: [{path, content}]}` | code optional; without code only `not_measured` explanations are produced |

## Projects

| Method | Path | Notes |
|---|---|---|
| GET | `/projects` | list with latest analysis + counts |
| GET | `/projects/{id}` | `{project, analyses[]}` |
| DELETE | `/projects/{id}` | deletes project, analyses, metrics, bullets, extracted files |
| POST | `/projects/{id}/rerun` | re-runs pipeline on retained files (409 if not retained) |

## Metrics & bullets

| Method | Path | Notes |
|---|---|---|
| GET | `/analyses/{id}/metrics` | all metrics with evidence fields |
| POST | `/projects/{id}/bullets` | generate 3–5 evidence-backed variations |
| GET | `/projects/{id}/bullets` | list saved bullets |
| PATCH | `/bullets/{id}` | edit bullet text (marks `is_edited`) |
| POST | `/projects/{id}/benchmarks` | **501** until the Phase 2 sandbox runner ships (honest refusal) |

## Integrations

| Method | Path | Notes |
|---|---|---|
| GET | `/github/repos` | real repos when a token is configured; otherwise demo list with `demo: true` |
| POST | `/github/connect` | OAuth code → encrypted token storage (501 if unconfigured) |

## Misc

| Method | Path | Notes |
|---|---|---|
| GET | `/dashboard` | totals, category distribution, recent projects/activity |
| GET | `/activity` | activity log |
| GET/PATCH | `/settings`, `/settings/profile` | profile (Phase 1 single-user) |
| GET | `/health` (no prefix) | `{status, demo_mode, llm_enabled}` |

Errors: JSON `{"detail": "..."}` with 400/404/409/413/429/501 semantics.
Rate limit: 60 mutations/min per IP per route group.
