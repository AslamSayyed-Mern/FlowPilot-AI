# FlowPilot AI — API Documentation

Interactive OpenAPI/Swagger docs are served at `GET /api/docs` when running the FastAPI backend.

## Authentication
- `POST /api/auth/register` — Register a new user (`email`, `password`, `full_name?`, `timezone?`)
- `POST /api/auth/login` — Authenticate and receive JWT `access_token` + HTTP-only `fp_refresh` cookie
- `POST /api/auth/refresh` — Rotate refresh cookie and issue a new `access_token`
- `POST /api/auth/logout` — Revoke refresh token and clear cookie
- `GET /api/auth/me` — Return the authenticated user's profile

## Workflows & Templates
- `GET /api/nodes` — List all registered node types and schemas
- `GET /api/templates` — List built-in workflow templates (`invoice_processing`, `lead_management`, `email_notification`, `daily_business_report`)
- `POST /api/templates/{template_key}/clone` — Clone a template into the user's workflows
- `GET /api/workflows` — List authenticated user's workflows
- `POST /api/workflows` — Create a new workflow and initial version
- `GET /api/workflows/{workflow_id}` — Fetch workflow + current definition (owner-only)
- `PUT /api/workflows/{workflow_id}` — Update workflow and append a new `WorkflowVersion`
- `DELETE /api/workflows/{workflow_id}` — Delete workflow (owner-only)
- `POST /api/workflows/{workflow_id}/validate` — Validate trigger, node types, cycles, connectivity, and required configs

## AI Workflow Assistant
- `POST /api/ai/generate` — Generate a validated `WorkflowDefinition` from natural language
- `POST /api/ai/refine` — Mutate an existing `WorkflowDefinition` from natural language
- `POST /api/ai/explain` — Generate a human-readable summary of a workflow
- `POST /api/ai/troubleshoot` — Analyze execution logs and explain failure root cause & retry safety

## Executions, Approvals & Dashboard
- `GET /api/dashboard/stats` — Aggregate workflow, execution, and approval counts
- `POST /api/workflows/{workflow_id}/test` — Run workflow in test mode (uses mock adapters)
- `POST /api/workflows/{workflow_id}/run` — Run workflow manually
- `POST /api/workflows/{workflow_id}/activate` — Activate workflow and register schedule if scheduled
- `POST /api/workflows/{workflow_id}/deactivate` — Deactivate workflow and disable schedule
- `GET /api/executions` — List user's executions
- `GET /api/executions/{execution_id}` — Get execution detail and redacted step logs
- `GET /api/executions/{execution_id}/stream` — Server-Sent Events stream for execution state
- `POST /api/executions/{execution_id}/cancel` — Request cancellation
- `POST /api/executions/{execution_id}/retry` — Retry failed execution without duplicating committed side effects
- `GET /api/approvals` — List user's approvals
- `POST /api/approvals/{approval_id}/approve` — Approve action and resume execution
- `POST /api/approvals/{approval_id}/reject` — Reject action and halt execution

## Integrations & Webhooks
- `GET /api/integrations` — List available integration adapters
- `GET /api/integrations/connections` — List user's connections (never exposes tokens)
- `POST /api/integrations/{provider}/connect` — Connect integration or initiate OAuth2 state
- `GET /api/integrations/{provider}/callback` — Validate OAuth2 state and store encrypted credentials
- `POST /api/integrations/connections/{connection_id}/test` — Test connection health
- `DELETE /api/integrations/connections/{connection_id}` — Disconnect integration
- `POST /api/webhooks/{workflow_id}` — Inbound HMAC-SHA256 (`X-FlowPilot-Signature`) webhook trigger
