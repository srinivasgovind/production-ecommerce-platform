"""App configuration: read from env vars (and a local .env file), validated at startup."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    # Where values come from, highest priority first: real env vars → .env file → defaults below.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["local", "test", "staging", "production"] = "local"  # env var: APP_ENV
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"  # env var: LOG_LEVEL
    log_format: Literal["json", "console"] = "json"  # json for servers; console = readable locally

    # Database: each part is its own env var (DB_HOST, DB_PORT, ...); on AWS only DB_HOST changes.
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "store"
    db_name: str = "store"
    db_password: SecretStr  # no default: missing DB_PASSWORD = startup error; hidden when printed

    # Connection pool, per app process. Sizing: requests/s x query time, and
    # (pool_size + max_overflow) x instances must stay below Postgres max_connections.
    db_pool_size: int = Field(default=5, ge=1)  # DB_POOL_SIZE
    db_max_overflow: int = Field(default=5, ge=0)  # DB_MAX_OVERFLOW
    db_pool_timeout_s: float = Field(default=2.0, gt=0)  # DB_POOL_TIMEOUT_S (library default: 30)
    db_connect_timeout_s: float = Field(default=3.0, gt=0)  # DB_CONNECT_TIMEOUT_S

    # Must stay below the load balancer's health-check timeout, or the LB sees a hang, not a 503.
    readiness_check_timeout_s: float = Field(default=1.0, gt=0)  # READINESS_CHECK_TIMEOUT_S

    @property
    def database_url(self) -> URL:
        """Full connection address, built from the parts (special characters are escaped)."""
        return URL.create(
            "postgresql+asyncpg",  # database type + async driver
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )

    @field_validator("log_level", mode="before")
    @classmethod
    def _uppercase(cls, value: object) -> object:
        # Accept LOG_LEVEL=debug as well as DEBUG (runs BEFORE the Literal check).
        return value.upper() if isinstance(value, str) else value


@lru_cache
def get_settings() -> Settings:
    """Read and validate config ONCE; every later call returns the same object."""
    return Settings()
