from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.api.ai import router as ai_router
from app.api.approvals import router as approvals_router
from app.api.auth import router as auth_router
from app.api.executions import router as executions_router
from app.api.integrations import router as integrations_router
from app.api.webhooks import router as webhooks_router
from app.api.workflows import router as workflows_router
from app.core.config import get_settings
from app.core.db import engine
from app.core.logging import configure_logging
from app.models import Base

configure_logging()
settings = get_settings()
limiter = Limiter(key_func=get_remote_address, enabled=settings.app_env != "test")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.is_dev and settings.database_url.startswith("sqlite"):
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(
    title="FlowPilot AI API",
    version="0.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(workflows_router)
app.include_router(ai_router)
app.include_router(integrations_router)
app.include_router(executions_router)
app.include_router(approvals_router)
app.include_router(webhooks_router)


@app.get("/health")
@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "env": settings.app_env}
