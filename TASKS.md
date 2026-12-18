# FlowPilot AI — Tasks

**Current phase:** 1 — Architecture and planning (awaiting your approval)

Do not start Phase 2 until this file says Phase 1 is **approved**.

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
- [ ] **Your approval** to start Phase 2

---

## Phase 2 — Foundation

- [ ] Pin Python/Node versions, `.env.example`, `.gitignore`, root `README.md`
- [ ] Docker Compose: Postgres 16, Redis 7, api, worker, beat, frontend
- [ ] FastAPI app, settings, logging, CORS, health checks
- [ ] SQLAlchemy models + Alembic initial migration
- [ ] Auth: register, login, logout, me, refresh cookie, password hash
- [ ] Vite React app, Tailwind, shadcn, router, auth pages, dashboard shell
- [ ] Protected routes; API client with credentials
- [ ] Tests: auth register/login/me isolation smoke
- [ ] Manual test notes

---

## Phase 3 — Schema + AI generator

- [ ] Pydantic `WorkflowDefinition` v1 + node config schemas
- [ ] Node registry (stubs allowed if handlers not live yet)
- [ ] Validator (trigger, types, cycles, connectivity, I/O)
- [ ] LLM provider protocol + Gemini + OpenAI + Fake
- [ ] LangGraph generate / refine / explain
- [ ] `POST /api/ai/generate|refine|explain`
- [ ] AI creator page
- [ ] Tests: schema reject unknown nodes; refine mutates existing graph

---

## Phase 4 — Visual builder

- [ ] React Flow canvas, distinct node categories
- [ ] Drag/drop, connect, delete, inspect/configure
- [ ] Undo/redo, zoom/pan, validation markers
- [ ] Save/load against API
- [ ] AI assistant panel (refine)
- [ ] Templates gallery (definitions only)
- [ ] Tests: serialize round-trip

---

## Phase 5 — Integrations

- [ ] Connector interface + registry
- [ ] Google OAuth (connect/callback/disconnect/test) — tokens encrypted
- [ ] Gmail, Sheets, Drive adapters (real + mock)
- [ ] Telegram adapter (real + mock)
- [ ] Webhook inbound + HMAC
- [ ] Marketplace + configuration pages
- [ ] Tests: OAuth state mismatch rejected; mock execute

---

## Phase 6 — Execution engine

- [ ] Interpreter: sequential, conditions, mapping, interpolation
- [ ] Celery `run_execution` task
- [ ] Test run vs live run
- [ ] Idempotency + timeout + cancel
- [ ] Invoice template executable on mocks
- [ ] Tests: engine unit + failed node path

---

## Phase 7 — Approvals + scheduler

- [ ] Pause on `requires_approval`
- [ ] Approval APIs + UI (approve/reject/edit-config if safe)
- [ ] Authorization: only owner
- [ ] Celery beat: hourly/daily/weekly + timezone
- [ ] Activate/deactivate
- [ ] Gmail poll trigger (mock clock in tests)
- [ ] Tests: reject stops; approve resumes once

---

## Phase 8 — Monitoring + recovery

- [ ] Execution list/detail, step logs, redaction
- [ ] SSE live updates
- [ ] Retry policies; no duplicate side effects
- [ ] Troubleshoot AI (`POST /api/ai/troubleshoot`)
- [ ] Dashboard real aggregates
- [ ] Tests: redaction; retry idempotency

---

## Phase 9 — Testing + security verification

- [ ] Fill pytest gaps listed in spec
- [ ] Vitest + RTL
- [ ] Playwright invoice E2E (mocks)
- [ ] Two-user isolation E2E
- [ ] Rate limit, SSRF checks, upload limits if any
- [ ] Fix all failing tests; do not skip silently

---

## Phase 10 — Deploy + docs

- [ ] GitHub Actions
- [ ] Vercel + Render/Railway instructions
- [ ] `docs/API_DOCUMENTATION.md`, `SECURITY.md`, `DEVELOPMENT_GUIDE.md`
- [ ] Architecture diagram in docs
- [ ] GitHub-ready README
- [ ] Four templates demo-ready

---

## After each phase (definition of done)

1. Explain what landed
2. List files
3. Run relevant tests; fix failures
4. Update this file
5. Update architecture docs if the design changed
6. Write **manual test** steps
