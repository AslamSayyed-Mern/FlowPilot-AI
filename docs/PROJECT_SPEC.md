# FlowPilot AI — Product Specification

**Status:** Phase 1 (planning). Not approved for implementation until you confirm this document.

**Product:** FlowPilot AI — a natural-language workflow automation SaaS (Zapier / n8n class), not a chatbot or static demo.

---

## 1. Problem

Teams can describe automations in English, but turning that intent into a **safe, repeatable, inspectable** workflow is hard. Generic LLM agents that run arbitrary code are unsafe. Visual builders without AI are slow.

FlowPilot splits the problem:

| Concern | Owner |
|---|---|
| Understand intent, propose a graph | LLM (LangGraph planner) |
| Decide what is allowed | Node registry + validator |
| Run side effects | Deterministic Python engine |
| Risky side effects | Human approval |
| Background work | Celery + Redis |

The LLM **never** executes Python, shell, or SQL. It may only select **registered node types**.

---

## 2. Primary user story

> “Whenever I receive an invoice by Gmail, extract vendor, invoice number, date, and total. Validate, append to Google Sheets, notify me on Telegram.”

Required path:

1. User authenticates.
2. User describes the automation (or picks a template).
3. AI returns a structured workflow JSON + explanation + clarification questions.
4. Validator accepts or rejects with human-readable errors.
5. Visual editor shows the graph; user can edit or refine in natural language.
6. User connects Gmail / Sheets / Telegram (OAuth or bot token). Tokens never reach the browser.
7. User tests with mock or live adapters.
8. Consequential writes pause for approval.
9. User activates. Scheduler or trigger starts runs.
10. User inspects execution history, logs (redacted), and can retry/cancel.

---

## 3. Personas

- **Operator:** creates and edits workflows, connects integrations, approves actions.
- **Observer (later):** read-only executions. Out of v1 unless it is cheap (same user, no extra role).
- **System:** Celery workers, beat scheduler, webhook receiver.

v1 is **single-tenant per user** (no orgs/teams). Ownership is `user_id` on every resource.

---

## 4. In-scope for v1 (MVP that is real software)

- Auth: register, login, logout, `me`, password hashing, JWT access + hashed refresh tokens, password-reset **architecture** (token table + hashed tokens; email send can be mocked if SMTP is unset).
- Dashboard stats from real queries.
- AI generate / refine / explain / troubleshoot against a **strict workflow schema**.
- Visual editor (React Flow): create, connect, delete, configure, undo/redo, save/load, validate, test.
- Integrations: Gmail, Google Sheets, Google Drive, Telegram, generic HTTP webhook. **Real adapters** + **mock adapters** for local/CI.
- Deterministic execution engine with sequential + conditional graphs, mapping, retries, timeouts, cancel, idempotency keys per step.
- Approval center for consequential nodes.
- Manual run, cron-like schedules (hourly/daily/weekly, timezone), Gmail **polling** as first email trigger.
- Execution history + SSE live updates.
- Four templates (invoice, lead, email notify, daily report).
- Docker Compose for Postgres, Redis, API, worker, beat, frontend.
- Automated tests (pytest, vitest, Playwright invoice path with mocks).

## 5. Explicitly out of scope for v1

- Multi-tenant orgs, SSO/SAML, RBAC beyond owner.
- Marketplace of third-party node plugins.
- True Gmail push (Pub/Sub) — designed for later; polling first.
- OCR as a custom ML model — use Gemini multimodal / document extract node behind the registry.
- Billing, usage metering, public API keys for customers.
- Mobile apps.
- Executing user- or model-generated code.
- Full n8n node parity.

---

## 6. Non-functional requirements

| Area | Target |
|---|---|
| Correctness | Invalid graphs never run. Unknown node types never run. |
| Isolation | User A cannot read User B workflows, logs, or credentials. |
| Secrets | Credentials encrypted at rest (Fernet/AES-GCM). Never in JSON logs or API responses. |
| Availability (dev) | Compose brings up all processes independently. |
| Latency | AI generate is async-friendly (request/response first; stream later if needed). Execution is background. |
| Safety | Prompt injection treated as untrusted input. Tool results untrusted. Approval required for write-class nodes. |

---

## 7. Node type taxonomy

Every executable unit is a **registered node**. Categories:

- **trigger:** `gmail.email_received`, `webhook.inbound`, `schedule.cron`
- **action:** `gmail.get_attachments`, `sheets.append_row`, `telegram.send_message`, `http.request`, `drive.download`
- **ai:** `ai.extract_fields`, `ai.classify`, `ai.summarize`, `ai.analyze` — LLM **inside a node**, still sandboxed (structured output only)
- **logic:** `logic.condition`, `logic.transform`, `logic.validate`
- **control:** `control.approval`

AI planner output must reference these IDs. Unknown IDs fail validation.

---

## 8. Consequential actions (always approval unless user disables per-node with explicit policy)

Default **require approval**:

- Sheets append/update
- Telegram send
- HTTP POST/PUT/PATCH/DELETE
- Gmail send (if added)
- Drive write/delete

Default **no approval** (still logged):

- Read-only Gmail/Drive/Sheets fetch
- Pure transform/validate
- AI extract/classify/summarize (no external write)

---

## 9. Success criteria for “complete”

A reviewer can:

1. Register and log in.
2. Generate the invoice workflow from English.
3. See it in the editor, refine with English, save.
4. Run tests with mock Gmail/Sheets/Telegram.
5. Hit an approval, reject it (execution stops), run again, approve (execution finishes).
6. Activate a daily schedule (mock data report).
7. View redacted logs.
8. Ask “why did this fail?” on a forced failure and get a sourced explanation.
9. Run `docker compose up` and the pytest/vitest suites with no live Google/Telegram accounts.
