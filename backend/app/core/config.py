from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_secret_key: str = Field(min_length=16)
    user_credentials_key: str = ""

    database_url: str = "postgresql+asyncpg://flowpilot:flowpilot@localhost:5432/flowpilot"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    jwt_access_ttl_minutes: int = 15
    jwt_refresh_ttl_days: int = 14
    cors_origins: str = "http://localhost:5173"

    llm_provider: str = "fake"
    gemini_api_key: str = ""
    openai_api_key: str = ""

    frontend_url: str = "http://localhost:5173"
    api_url: str = "http://localhost:8000"
    smtp_url: str = ""

    cookie_secure: bool = False
    refresh_cookie_name: str = "fp_refresh"

    @field_validator("app_secret_key")
    @classmethod
    def secret_not_default_in_prod(cls, value: str) -> str:
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def is_dev(self) -> bool:
        return self.app_env == "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()
