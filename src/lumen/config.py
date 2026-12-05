from datetime import timedelta
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # One connection per database role (least privilege):
    # - database_url: the application, as lumen_app (user data, always through RLS)
    # - auth_database_url: the auth service, as lumen_auth (users + auth schema)
    # - admin_database_url: migrations and dev tooling, as the owner (bypasses RLS)
    database_url: str = "postgresql+psycopg://lumen_app:lumen_app@localhost:5432/lumen"
    auth_database_url: str = "postgresql+psycopg://lumen_auth:lumen_auth@localhost:5432/lumen"
    admin_database_url: str = "postgresql+psycopg://lumen:lumen@localhost:5432/lumen"
    # Owner of the test database; tests switch roles with SET LOCAL ROLE.
    test_database_url: str = "postgresql+psycopg://lumen:lumen@localhost:5432/lumen_test"

    # Sessions (env values accept ISO 8601 durations, e.g. SESSION_IDLE_TIMEOUT=PT12H).
    session_idle_timeout: timedelta = timedelta(hours=12)
    session_absolute_timeout: timedelta = timedelta(days=7)
    session_touch_interval: timedelta = timedelta(minutes=5)

    # HTTP layer (spec 001). SECRET_KEY has no default: the app refuses to start without it.
    secret_key: SecretStr | None = None
    allowed_origins: list[str] = ["http://localhost:5173"]
    cookie_secure: bool = True
    # The built frontend (`make run`). None serves the API only.
    web_dist: Path | None = None

    # The local model behind free-text check-ins (spec 006). Must stay on this machine.
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str | None = None

    # Hosted calls (spec 012). `true` forces local-only mode for everyone on this server.
    local_only_mode: bool = False
    # The hosted model and its key. No key means hosted calls are unavailable (not_configured).
    hosted_model: str = "gpt-6-luna"
    hosted_api_key: SecretStr | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
