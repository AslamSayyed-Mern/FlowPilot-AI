# FlowPilot AI

Natural-language-powered workflow automation SaaS platform built with **React + TypeScript + React Flow** on the frontend and **FastAPI + LangGraph + SQLAlchemy + Celery + PostgreSQL + Redis** on the backend.

## Architecture & Docs
- [Project Specification](docs/PROJECT_SPEC.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [Dependencies & Risks](docs/DEPENDENCIES_AND_RISKS.md)
- [Development Tasks](TASKS.md)

## Quick Start (Docker Compose)
```bash
cp .env.example .env
docker compose up --build
```
- Frontend: http://localhost:5173
- Backend API Docs: http://localhost:8000/api/docs

## Local Development (Without Docker)
### Backend
```bash
cd backend
python -m venv .venv
.venv/Scripts/activate   # Windows
pip install -r requirements.txt aiosqlite
uvicorn app.main:app --reload
```
Run backend tests:
```bash
cd backend
pytest
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```
