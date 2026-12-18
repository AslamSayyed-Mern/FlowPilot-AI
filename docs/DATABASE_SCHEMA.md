# FlowPilot AI — Database Schema (Phase 1)

PostgreSQL. UUID primary keys (`uuid4`). Timestamps `timestamptz`. JSONB for graphs and metadata. All user-owned tables have `user_id` (or `owner_id`) and indexes for list queries.

Encryption: `user_connections.credentials_encrypted` is bytea/text ciphertext. App-level encryption; not plaintext JSON.

---

## Entity relationship (logical)

```
users 1──* workflows 1──* workflow_versions
users 1──* user_connections *──1 integrations (catalog)
users 1──* executions *──1 workflows
executions 1──* execution_steps
executions 1──* approvals
workflows 1──* scheduled_jobs
users 1──* audit_logs
users 1──* refresh_tokens
users 1──* password_reset_tokens
users 1──* oauth_states
executions 1──* webhook_events (optional inbox)
```

---

## Tables

### users

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| email | citext unique not null | |
| hashed_password | text not null | |
| full_name | text | |
| is_active | bool default true | |
| timezone | text default `UTC` | IANA |
| created_at, updated_at | timestamptz | |

### refresh_tokens

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK users ON DELETE CASCADE | |
| token_hash | text unique not null | |
| expires_at | timestamptz not null | |
| revoked_at | timestamptz | |
| created_at | timestamptz | |
| user_agent, ip | text | optional audit |

### password_reset_tokens

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK | |
| token_hash | text unique not null | |
| expires_at | timestamptz not null | |
| used_at | timestamptz | |

### oauth_states

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK | |
| provider | text not null | |
| state | text unique not null | CSRF |
| code_verifier | text | PKCE, encrypted or short-lived |
| expires_at | timestamptz | |
| redirect_after | text | |

### integrations

Catalog seed (also mirrored in code). DB row lets the marketplace stay data-driven.

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| provider_key | text unique | `gmail`, `google_sheets`, … |
| display_name | text | |
| auth_type | text | `oauth2`, `api_token`, `webhook` |
| is_enabled | bool | |
| manifest | jsonb | triggers/actions metadata |

### user_connections

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK | unique(user_id, provider, account_label) |
| provider | text not null | |
| account_label | text | e.g. email address |
| status | text | `connected`, `error`, `revoked` |
| credentials_encrypted | bytea not null | |
| scopes | text[] | |
| metadata | jsonb | non-secret profile |
| last_tested_at | timestamptz | |
| created_at, updated_at | timestamptz | |

### workflows

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| owner_id | uuid FK users | |
| name | text not null | |
| description | text | |
| status | text | `draft`, `active`, `inactive` |
| current_version_id | uuid FK workflow_versions nullable | |
| is_template | bool default false | system templates: `owner_id` null **or** seeded system user |
| template_key | text unique nullable | `invoice_processing`, … |
| created_at, updated_at | timestamptz | |

Index: `(owner_id, updated_at desc)`.

### workflow_versions

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| workflow_id | uuid FK ON DELETE CASCADE | |
| version_number | int not null | unique(workflow_id, version_number) |
| definition | jsonb not null | `WorkflowDefinition` |
| created_by | uuid FK users | |
| created_at | timestamptz | |
| notes | text | |

GIN index on `definition` only if we query inside JSON; v1 likely not needed.

### executions

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| workflow_id | uuid FK | |
| workflow_version_id | uuid FK | |
| owner_id | uuid FK | denormalized for isolation |
| status | text | `queued`, `running`, `waiting_approval`, `completed`, `failed`, `cancelled`, `rejected` |
| trigger_type | text | `manual`, `test`, `schedule`, `gmail_poll`, `webhook` |
| trigger_payload | jsonb | redacted/truncated |
| context | jsonb | checkpoint |
| current_node_id | text | |
| idempotency_key | text unique nullable | |
| cancel_requested | bool default false | |
| error_summary | text | |
| started_at, completed_at | timestamptz | |
| duration_ms | int | |
| created_at | timestamptz | |

Index: `(owner_id, created_at desc)`, `(workflow_id, created_at desc)`, `(status)` for dashboards.

### execution_steps

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| execution_id | uuid FK ON DELETE CASCADE | |
| node_id | text not null | |
| node_type | text not null | |
| status | text | `pending`, `running`, `success`, `failed`, `skipped`, `waiting_approval` |
| attempt | int default 1 | |
| input_redacted | jsonb | |
| output_redacted | jsonb | |
| error_message | text | |
| retry_count | int default 0 | |
| side_effect_committed | bool default false | |
| external_ref | text | adapter idempotency |
| started_at, completed_at | timestamptz | |

unique `(execution_id, node_id, attempt)` where useful.

### approvals

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| execution_id | uuid FK | |
| execution_step_id | uuid FK | |
| workflow_id | uuid FK | |
| owner_id | uuid FK | |
| node_id | text | |
| action_description | text | |
| target_service | text | |
| risk_level | text | `low`, `medium`, `high` |
| payload_preview | jsonb | data to send (redact secrets) |
| status | text | `pending`, `approved`, `rejected` |
| decided_by | uuid FK | must equal owner_id in v1 |
| decided_at | timestamptz | |
| decision_note | text | |
| created_at | timestamptz | |

Index: `(owner_id, status, created_at desc)`.

### scheduled_jobs

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| workflow_id | uuid FK unique | one schedule per workflow in v1 |
| owner_id | uuid FK | |
| kind | text | `hourly`, `daily`, `weekly`, `cron` |
| cron_expr | text | |
| timezone | text not null | |
| next_run_at | timestamptz | |
| last_run_at | timestamptz | |
| enabled | bool | |
| created_at, updated_at | timestamptz | |

Index: `(enabled, next_run_at)` for beat.

### audit_logs

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK nullable | |
| action | text not null | |
| resource_type | text | |
| resource_id | uuid | |
| ip | text | |
| metadata | jsonb | no secrets |
| created_at | timestamptz | |

Index: `(user_id, created_at desc)`.

### webhook_events (inbound inbox)

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| workflow_id | uuid FK | |
| owner_id | uuid FK | |
| secret_id | text | which signing secret |
| payload | jsonb | size-capped |
| signature_valid | bool | |
| processed | bool | |
| execution_id | uuid FK nullable | |
| received_at | timestamptz | |

---

## Permission rule

Every service method loads by **id + owner_id**. No “get by id” without owner. Templates are the only shared rows (`is_template=true`), cloned into the user’s `workflows` on use.
