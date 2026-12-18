# FlowPilot AI — Security Controls

1. **No Arbitrary AI Code Execution:** LLMs may only emit `WorkflowDefinition` v1 JSON referencing registered node types in `app.workflow.registry.NODE_REGISTRY`. Model-generated Python, shell, or SQL is never executed.
2. **Authentication & Password Hashing:** Passwords are hashed using Argon2 (`argon2-cffi`). Access tokens are short-lived HS256 JWTs; refresh tokens are opaque random secrets stored hashed (SHA-256) in `refresh_tokens` and delivered via `HttpOnly`, `SameSite=Lax` cookies.
3. **Strict Owner Isolation:** Every workflow, execution, approval, connection, and webhook query filters by `owner_id == current_user.id` (or `user_id`). Cross-user access returns `404`.
4. **Encrypted Credential Storage:** OAuth tokens and API bot tokens are encrypted at rest with Fernet (`cryptography`) using `USER_CREDENTIALS_KEY`. Raw credentials are never returned in API responses or logs.
5. **Log Redaction:** `app.core.redaction.redact_data` masks sensitive keys (`token`, `secret`, `password`, `api_key`, `authorization`) before persisting `trigger_payload`, `input_redacted`, `output_redacted`, or `payload_preview`.
6. **OAuth2 CSRF Protection:** `oauth_states` stores a short-lived cryptographic `state` bound to `user_id` and `provider`; mismatched or expired callbacks are rejected.
7. **SSRF Protection:** `app.utils.ssrf.validate_safe_url` blocks `localhost`, loopback, link-local (`169.254.x.x`), and private RFC1918 IP ranges on outbound HTTP requests.
8. **Human Approval Gate:** Consequential external actions pause in `waiting_approval` and only resume after an authorized owner decision.
9. **Webhook Integrity:** Inbound webhooks verify `X-FlowPilot-Signature` using `hmac.compare_digest` and enforce a 512 KB payload cap.
