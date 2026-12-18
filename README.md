# FlowPilot AI

Natural-language workflow automation (Zapier / n8n class). The LLM proposes graphs; a deterministic engine executes **registered** nodes only.

**Status:** Phase 1 planning. Application code is not started. Read the docs and approve before implementation.

## Documents

- [Product spec](docs/PROJECT_SPEC.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Database schema](docs/DATABASE_SCHEMA.md)
- [Dependencies and risks](docs/DEPENDENCIES_AND_RISKS.md)
- [Task board](TASKS.md)

## Intended stack

React + TypeScript + Vite (frontend) · FastAPI + PostgreSQL + Redis + Celery (backend) · LangGraph + Gemini (planning only)

## Local development

Phase 2 will add `docker compose up` and `.env.example`. Do not expect a running app yet.
