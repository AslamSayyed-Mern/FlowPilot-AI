# FlowPilot AI — Development & Deployment Guide

## Local Development (Windows / macOS / Linux)
### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt aiosqlite
set APP_SECRET_KEY=dev-secret-key-at-least-32-chars
set DATABASE_URL=sqlite+aiosqlite:///./dev.db
uvicorn app.main:app --reload
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Vite proxies `/api/*` to `http://localhost:8000`.

## Running Automated Tests
- **Backend (`pytest`):**
  ```bash
  cd backend
  pytest -v
  ```
- **Frontend (`vitest` + `tsc` + `vite build`):**
  ```bash
  cd frontend
  npm test
  npm run build
  ```

## Production Deployment
- **Containers:** Use `docker compose up --build` (runs PostgreSQL 16, Redis 7, FastAPI `api`, Celery `worker`, Celery `beat`, and `frontend`).
- **Managed Hosting:**
  - **Frontend:** Deploy `frontend/` to Vercel (`npm run build`, output `dist/`, set `VITE_API_URL` to your backend URL).
  - **Backend + Workers:** Deploy `backend/` to Render or Railway with Managed PostgreSQL (`DATABASE_URL=postgresql+asyncpg://...`) and Redis (`REDIS_URL` / `CELERY_BROKER_URL`). Run `alembic upgrade head` on release.
  - Set `APP_ENV=production`, strong `APP_SECRET_KEY`, `USER_CREDENTIALS_KEY`, `COOKIE_SECURE=true`, and `LLM_PROVIDER=gemini` with `GEMINI_API_KEY`.
