"""Application settings loaded from environment variables and ``.env``."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration of the backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Sport Management USV API"
    database_url: str = (
        "postgresql+psycopg://usv_admin:usv_dev_pass"
        "@localhost:5432/sport_management_usv"
    )
    # Sync endpoints run in AnyIO's threadpool (40 threads). The pool must
    # hold at least that many connections: otherwise every thread can end
    # up waiting for a connection that only a busy thread can release
    # (KAN-57).
    db_pool_size: int = 20
    db_max_overflow: int = 30
    db_pool_timeout_seconds: int = 10
    cors_origins: str = "http://localhost:5173"
    jwt_secret_key: str = "dev-only-secret-key-change-me-0123456789abcdef"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    # Failed logins allowed per email + IP in the window, then 429 (KAN-58).
    login_max_failures: int = 5
    login_window_seconds: int = 300
    # The JWT travels in an HttpOnly cookie so frontend JavaScript (and any
    # XSS payload) cannot read it.
    auth_cookie_name: str = "sportUsv_access_token"
    # Must be true in production (HTTPS); false only for local http.
    auth_cookie_secure: bool = False
    # "strict" keeps the cookie off cross-site requests (CSRF protection).
    # Use "none" (with secure=true) only if the frontend is on another site.
    auth_cookie_samesite: Literal["strict", "lax", "none"] = "strict"

    @property
    def cors_origin_list(self) -> list[str]:
        """Return the allowed CORS origins from the comma-separated value."""
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings."""
    return Settings()
