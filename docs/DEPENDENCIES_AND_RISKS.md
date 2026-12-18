# Dependencies, versions, and risks

Phase 1 planning artifact. Pin exact versions in lockfiles during Phase 2 after checking current stable releases.

---

## Runtime

| Piece | Planned |
|---|---|
| Python | 3.12 |
| Node | 22 LTS |
| PostgreSQL | 16 |
| Redis | 7 |
| Docker Compose | v2 |

---

## Backend packages (intent)

- fastapi, uvicorn[standard], pydantic v2, pydantic-settings
- sqlalchemy[asyncio] 2.x, asyncpg, alembic
- redis, celery[redis]
- httpx, python-jose or PyJWT, pwdlib/argon2
- cryptography (Fernet or AES-GCM)
- langgraph, langchain-google-genai, optional openai
- slowapi or custom Redis rate limit
- pytest, pytest-asyncio, httpx

Google: `google-auth`, `google-api-python-client` (or REST via httpx). Verify current Gmail/Sheets/Drive OAuth scopes before coding.

---

## Frontend packages (intent)

- react 18, react-dom, react-router-dom, typescript, vite
- tailwindcss, shadcn/ui (Radix), lucide-react
- @xyflow/react
- @tanstack/react-query, zustand
- react-hook-form, @hookform/resolvers, zod
- vitest, @testing-library/react, playwright

---

## External services

| Service | Required for demo | Required for CI |
|---|---|---|
| Gemini API | AI generate (or FakeProvider) | FakeProvider |
| OpenAI | optional | no |
| Google Cloud OAuth client | live Gmail/Sheets/Drive | no |
| Telegram bot | live notify | no |
| SMTP | password reset emails | no |

---

## Implementation dependencies (order)

```
Auth + DB
  → Workflow schema + validator + registry stubs
    → AI planner (needs registry IDs)
    → Editor (needs schema)
      → Adapters (need encrypted connections)
        → Engine (needs adapters + validator)
          → Approvals (engine pause)
          → Scheduler (engine run)
            → SSE + troubleshoot
              → E2E + deploy
```

Cannot honestly finish the editor “test run” before the engine. Can finish **save/validate** earlier.

---

## Technical risks

| Risk | Impact | Mitigation |
|---|---|---|
| LLM emits invalid / hallucinated node types | Broken or unsafe graphs | Strict Pydantic + registry allowlist; retry once; surface errors |
| Prompt injection via email/PDF/webhook | Planner follows attacker text | Untrusted wrapping; no code exec; planner cannot add node types |
| Duplicate Sheets rows / Telegram spam on retry | User harm | Step idempotency + `side_effect_committed` |
| OAuth token leakage | Account takeover | Encrypt at rest; never serialize to frontend or logs |
| Gmail polling quota / latency | Missed invoices | Bounded poll, cursor/`historyId`, backoff; design for push later |
| LangGraph + Celery complexity | Slippage | Keep LangGraph in API process; Celery only for execution |
| JSONB + SQLite in tests | False CI greens | Use Postgres in CI |
| React Flow state vs server definition drift | Lost edits | Single serializer; version on save |
| Gemini structured output mismatch | Fragile AI | Provider adapter + schema retry; FakeProvider fixtures |
| SSRF on HTTP node | Cloud metadata theft | Block private IPs, redirects, file/gopher |
| Scope creep (full n8n) | Never ships | v1 node list frozen in PROJECT_SPEC |

---

## Open questions (defaults if you say nothing)

1. **Auth cookie domain** — localhost vs production domain; default: env-driven.
2. **System templates** — seed in migration vs JSON files; default: JSON in repo + migration seed.
3. **Live `/test`** — default mock-only unless checkbox + connected account.
4. **Password reset email** — default skip send in dev, implement provider in Phase 2.
5. **Org/teams** — default v1 single user ownership.
