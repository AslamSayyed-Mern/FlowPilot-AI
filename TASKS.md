# FlowPilot AI — Tasks

**Current phase:** All Phases (1–10) completed and verified.

Phase 1 is **approved**.

---

## Six-week plan

| Week | Dates (indicative) | Phases | Outcome you can click |
|---|---|---|---|
| 1 | Kickoff | 1–2 | Compose up, register/login, empty dashboard, Postgres+Redis |
| 2 | | 3 | Workflow JSON schema, validator, AI generate/refine with Fake/Gemini |
| 3 | | 4 | React Flow editor save/load/undo, AI panel wired |
| 4 | | 5–6 | Registry + mock/real adapters; engine runs invoice template on mocks |
| 5 | | 7–8 | Approvals, schedules, Gmail poll hook, SSE logs, retries |
| 6 | | 9–10 | Test suite, security pass, deploy docs, templates polished |

---

## Phase 1 — Plan (this phase)

- [x] Analyze requirements
- [x] Propose architecture
- [x] Identify dependencies and risks
- [x] Design database schema
- [x] Create monorepo folder skeleton
- [x] Write `docs/PROJECT_SPEC.md`, `docs/ARCHITECTURE.md`, `docs/DATABASE_SCHEMA.md`, `TASKS.md`
- [x] **Your approval** to start Phase 2

---

## Phase 2 — Foundation

- [x] Pin Python/Node versions, `.env.example`, `.gitignore`, root `README.md`
- [x] Docker Compose: Postgres 16, Redis 7, api, worker, beat, frontend
- [x] FastAPI app, settings, logging, CORS, health checks
- [x] SQLAlchemy models + Alembic initial migration
- [x] Auth: register, login, logout, me, refresh cookie, password hash
- [x] Vite React app, Tailwind, shadcn, router, auth pages, dashboard shell
- [x] Protected routes; API client with credentials
- [x] Tests: auth register/login/me isolation smoke
- [x] Manual test notes

---

## Phase 3 — Schema + AI generator

- [x] Pydantic `WorkflowDefinition` v1 + node config schemas
- [x] Node registry (stubs allowed if handlers not live yet)
- [x] Validator (trigger, types, cycles, connectivity, I/O)
- [x] LLM provider protocol + Gemini + OpenAI + Fake
- [x] LangGraph generate / refine / explain
- [x] `POST /api/ai/generate|refine|explain`
- [x] AI creator page
- [x] Tests: schema reject unknown nodes; refine mutates existing graph

---

## Phase 4 — Visual builder

- [x] React Flow canvas, distinct node categories
- [x] Drag/drop, connect, delete, inspect/configure
- [x] Undo/redo, zoom/pan, validation markers
- [x] Save/load against API
- [x] AI assistant panel (refine)
- [x] Templates gallery (definitions only)
- [x] Tests: serialize round-trip

---

## Phase 5 — Integrations

- [x] Connector interface + registry
- [x] Google OAuth (connect/callback/disconnect/test) — tokens encrypted
- [x] Gmail, Sheets, Drive adapters (real + mock)
- [x] Telegram adapter (real + mock)
- [x] Webhook inbound + HMAC
- [x] Marketplace + configuration pages
- [x] Tests: OAuth state mismatch rejected; mock execute

---

## Phase 6 — Execution engine

- [x] Interpreter: sequential, conditions, mapping, interpolation
- [x] Celery `run_execution` task
- [x] Test run vs live run
- [x] Idempotency + timeout + cancel
- [x] Invoice template executable on mocks
- [x] Tests: engine unit + failed node path

---

## Phase 7 — Approvals + scheduler

- [x] Pause on `requires_approval`
- [x] Approval APIs + UI (approve/reject/edit-config if safe)
- [x] Authorization: only owner
- [x] Celery beat: hourly/daily/weekly + timezone
- [x] Activate/deactivate
- [x] Gmail poll trigger (mock clock in tests)
- [x] Tests: reject stops; approve resumes once

---

## Phase 8 — Monitoring + recovery

- [x] Execution list/detail, step logs, redaction
- [x] SSE live updates
- [x] Retry policies; no duplicate side effects
- [x] Troubleshoot AI (`POST /api/ai/troubleshoot`)
- [x] Dashboard real aggregates
- [x] Tests: redaction; retry idempotency

---

## Phase 9 — Testing + security verification

- [x] Fill pytest gaps listed in spec
- [x] Vitest + RTL
- [x] Playwright invoice E2E (mocks)
- [x] Two-user isolation E2E
- [x] Rate limit, SSRF checks, upload limits if any
- [x] Fix all failing tests; do not skip silently

---

## Phase 10 — Deploy + docs

- [x] GitHub Actions
- [x] Vercel + Render/Railway instructions
- [x] `docs/API_DOCUMENTATION.md`, `SECURITY.md`, `DEVELOPMENT_GUIDE.md`
- [x] Architecture diagram in docs
- [x] GitHub-ready README
- [x] Four templates demo-ready

---

## After each phase (definition of done)

1. Explain what landed
2. List files
3. Run relevant tests; fix failures
4. Update this file
5. Update architecture docs if the design changed
6. Write **manual test** steps
