# FlowPilot AI — Architecture

**Status:** Phase 1 proposal. Implementation starts only after approval.

---

## 1. Simple picture

Think of four people in a factory:

1. **Reception (FastAPI)** — login, save workflows, start runs, collect approvals.
2. **Architect (LangGraph + Gemini)** — listens to English, draws a blueprint (JSON graph), never touches machines.
3. **Inspector (validator + node registry)** — stamps the blueprint only if every box is a known machine and wires make sense.
4. **Shop floor (execution engine + Celery)** — runs the stamped blueprint, step by step. If a step would send money-like side effects (Sheets, Telegram, HTTP writes), it **stops and waits for a human**.

Postgres is the filing cabinet. Redis is the job queue and short-lived cache.

```
Browser (React)
    REST + SSE
FastAPI
    ├── Auth / CRUD / Approvals / Integrations
    ├── AI facade  →  LangGraph planner  →  LLM provider (Gemini | OpenAI)
    ├── Validator  →  Node registry
    └── Execution API  →  Celery tasks
Celery worker  →  Execution engine  →  Integration adapters (real | mock)
Celery beat    →  Schedules + Gmail poll
PostgreSQL     Redis
```

Processes are independent: `frontend`, `api`, `worker`, `beat`, `postgres`, `redis`.

---

## 2. Why this split

| Bad design | What we do instead |
|---|---|
| LLM writes and runs Python | LLM emits `WorkflowDefinition` JSON only |
| One giant “agent” that calls APIs | Registered adapters with schemas and idempotency |
| Frontend stores OAuth tokens | Tokens encrypted in DB; frontend sees `connected: true` |
| Chat UI pretending to be Zapier | Graph is the source of truth; chat only mutates the graph |

---

## 3. Backend module map

```
backend/app/
  api/            HTTP routers (thin)
  core/           config, security, db, logging, rate limit
  models/         SQLAlchemy
  schemas/        Pydantic API + WorkflowDefinition
  services/       use-cases (auth, workflows, executions, approvals)
  ai/             provider abstraction, prompts, LangGraph graphs
  workflow/       registry, validator, engine, mapping, interpolator
  integrations/   gmail, sheets, drive, telegram, webhook (+ mocks)
  workers/        Celery app + tasks
  scheduler/      beat entries, pollers
  utils/          encryption, redaction, ids
```

**Dependency rule:** `api` → `services` → `workflow` / `ai` / `integrations`. Adapters must not import FastAPI. Engine must not import LangGraph.

---

## 4. LLM provider abstraction

```python
class LLMProvider(Protocol):
    async def complete_structured(self, *, messages, schema: type[BaseModel]) -> BaseModel: ...
```

- `GeminiProvider` (primary)
- `OpenAIProvider` (optional)
- `FakeProvider` (tests)

LangGraph graph nodes call the protocol, not the vendor SDK. Switching providers is an env var (`LLM_PROVIDER=gemini|openai|fake`).

Planner graph (conceptual):

1. `understand` — extract trigger, actions, conditions, missing info
2. `select_nodes` — map to registry IDs only
3. `build_graph` — `WorkflowDefinition` v1
4. `validate` — same validator the API uses
5. `clarify_or_return` — questions if invalid or incomplete

Refine graph takes `{current_definition, user_instruction}` and returns a **patch applied to the same graph**, not a new unrelated workflow.

Troubleshoot graph is **read-only**: execution + steps + errors in, explanation out. No mutations.

**Prompt-injection:** system prompt forbids following instructions inside email bodies, PDFs, webhook payloads, or node outputs. Those are wrapped as `UNTRUSTED_DATA`. Planner tools cannot register new node types.

---

## 5. Workflow definition (versioned)

Canonical Pydantic model `WorkflowDefinition` with `schema_version: "1.0"`.

Top-level fields: `id`, `name`, `description`, `trigger`, `nodes[]`, `edges[]`, `viewport`, `retry_defaults`, `timeout_seconds`, `approval_policy`, `version`.

Each node:

- `id`, `type` (registry key), `label`, `category`
- `position {x,y}`
- `config` (validated against that node’s config schema)
- `input_mapping` (JSON-pointer / template from context)
- `retry`, `timeout_seconds`, `requires_approval`

Edges: `source`, `target`, `source_handle` (`true` / `false` / default).

The editor and the engine share this JSON. Postgres stores it as **JSONB** on `workflow_versions.definition`.

---

## 6. Execution engine

Deterministic interpreter:

1. Load workflow version; validate.
2. Insert `executions` row (`queued` → `running`).
3. Build context: `trigger.payload`, `nodes.{id}.output`, `vars`.
4. Walk from trigger successor(s).
5. For each node: resolve inputs → if `requires_approval` and not pre-approved, create `approvals` row, set execution `waiting_approval`, **return**.
6. On approve: resume from checkpoint (`current_node_id` + context snapshot).
7. Call adapter `execute(ctx)` with timeout.
8. Persist `execution_steps` (redacted I/O).
9. Branch on condition nodes.
10. Retry per policy; never retry a step whose adapter reported `side_effect_committed=true` without idempotency replay.
11. Terminal: `completed` | `failed` | `cancelled` | `rejected`.

**Idempotency:** `idempotency_key = hash(execution_id, node_id, attempt_scope)`. Adapters that write externally must use provider idempotency where available, or store `external_ref` and skip if already written.

**Cancellation:** worker checks `executions.cancel_requested` between nodes.

Engine runs **inside Celery** for `/run`, schedule, and poll. `/test` may run a **sandboxed** path that forces mock adapters and limited steps, still on a worker so the API process stays non-blocking.

---

## 7. Integration architecture

Each provider module exports:

- `manifest` (name, triggers, actions, auth type, schemas)
- `OAuthHandler` or `TokenHandler`
- `execute(action_id, config, inputs, secrets) -> NodeResult`

Registry: `INTEGRATIONS[provider]`.

Auth:

- Google: OAuth 2.0 authorization code, `state` CSRF, PKCE. Tokens encrypted (`USER_CREDENTIALS_KEY`). Refresh on 401.
- Telegram: bot token stored encrypted; connection test = `getMe`.
- Webhook: platform generates inbound URL + secret; HMAC verification.

Frontend never receives access/refresh tokens. Callback hits **backend** only.

**SSRF:** HTTP node URL allowlist/blocklist (no link-local, no metadata IPs), scheme `https` default, size and time limits.

---

## 8. Frontend architecture

- Vite + React + TypeScript
- Routes behind auth layout (sidebar)
- TanStack Query for server state
- Zustand for editor UI (selection, undo stack, assistant panel)
- React Hook Form + Zod on forms
- React Flow for graph; serialize to `WorkflowDefinition`
- SSE client for execution live updates

Pages match the spec: login, register, dashboard, workflows, AI creator, editor, templates, marketplace, connection config, approvals, executions, execution detail, settings.

---

## 9. Auth and security (v1)

- Passwords: Argon2id (or bcrypt if ops simpler; prefer Argon2id).
- Access JWT (~15 min), refresh token random, **hashed in DB**, httpOnly Secure cookie.
- CORS allowlist from env.
- Rate limit (slowapi or Redis) on auth and AI routes.
- Resource queries always `WHERE owner_id = current_user.id`.
- Audit log for auth, connection CRUD, approve/reject, activate, run.
- Log redaction: emails, tokens, Authorization headers, likely card/IBAN patterns.

Password reset: create hashed token + expiry; email link; rotate password; invalidate refresh sessions. If `SMTP_URL` missing, log reset URL only in **development**.

---

## 10. Live monitoring

- Persist every step.
- SSE endpoint `GET /api/executions/{id}/events` (auth). Worker publishes to Redis pub/sub; API subscribes.
- WebSockets are optional later; SSE is enough for logs and status.

---

## 11. Deployment topology

| Process | Dev | Prod (target) |
|---|---|---|
| Frontend | Vite | Vercel |
| API | Uvicorn | Render/Railway |
| Worker | Celery | same platform worker |
| Beat | Celery beat | same |
| Postgres | Compose / managed | managed |
| Redis | Compose / managed | managed |

GitHub Actions: lint, pytest, vitest, Playwright (mock). No live OAuth in CI.

---

## 12. Schema ownership

See [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md). Alembic is the only production schema path.

---

## 13. Testing strategy

- **Unit:** validator, interpolator, condition eval, each adapter with httpx mock.
- **API:** httpx `AsyncClient` + test Postgres (or SQLite only if JSONB/UUID parity is proven; prefer Postgres service in CI).
- **Engine:** sequential, branch, retry, approval pause/resume, cancel, idempotent replay.
- **Frontend:** forms, editor serialize/deserialize.
- **E2E:** invoice template mock path, failed API, invalid graph, reject/approve, isolation between two users.

---

## 14. Decisions locked unless you object

1. Monolith backend (not microservices).
2. JWT access + httpOnly refresh cookie.
3. Gemini primary, OpenAI optional, Fake for tests.
4. Celery + Redis, not a custom queue.
5. SSE not WebSockets for v1.
6. Gmail polling, not Pub/Sub, in v1.
7. No org/team model in v1.
8. AI nodes allowed, but only structured I/O through the registry.
9. `/test` always uses mock adapters unless `allow_live_test=true` and connections exist.
10. Workflow JSON schema version `"1.0"` with additive evolution.
