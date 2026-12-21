"""
Configuration settings using Pydantic Settings.
Reads configuration from environment variables.
"""
import os
from functools import lru_cache
from typing import Annotated, List, Optional, Tuple
from urllib.parse import quote_plus

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


def _settings_env_file() -> Optional[Tuple[str, ...]]:
    """Load local .env only outside Docker (containers must use injected env)."""
    if os.getenv("RUNNING_IN_DOCKER", "").strip() in {"1", "true", "yes"}:
        return None
    if os.path.isfile(".env"):
        return (".env",)
    return None


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Runtime environment
    app_env: str = Field(
        default="development",
        description="Runtime environment: development | staging | production",
    )
    public_base_url: str = Field(
        default="",
        description="Public base URL for the application (used behind reverse proxy)",
    )

    # Judge0 API Configuration
    judge0_url: str = Field(
        default="http://localhost:2358",
        description="Base URL for the Judge0 API",
    )
    judge0_api_key: str = Field(
        default="",
        description="API key for Judge0 authentication (X-Auth-Token header)",
    )

    # Database Configuration
    db_host: str = Field(default="localhost", description="MySQL host")
    db_port: int = Field(default=3306, description="MySQL port")
    db_name: str = Field(default="btccode_studio", description="MySQL database name")
    db_user: str = Field(default="root", description="MySQL username")
    db_password: str = Field(default="", description="MySQL password")
    db_pool_size: int = Field(default=10, description="SQLAlchemy pool size")
    db_max_overflow: int = Field(default=20, description="SQLAlchemy max overflow")
    db_echo: bool = Field(default=False, description="Echo SQL statements")

    # JWT / Auth
    jwt_secret_key: str = Field(
        default="change-me-in-production",
        description="Secret key used to sign JWT access tokens",
    )
    jwt_algorithm: str = Field(default="HS256", description="JWT signing algorithm")
    access_token_expire_minutes: int = Field(
        default=60,
        description="Access token lifetime in minutes",
    )

    # Quotas / rate limits
    default_daily_execution_limit: int = Field(default=100)
    default_monthly_execution_limit: int = Field(default=3000)
    default_rate_limit_per_minute: int = Field(default=10)
    auth_rate_limit_per_minute_ip: int = Field(
        default=20,
        description="Max login/register attempts per IP per minute",
    )
    auth_rate_limit_per_minute_email: int = Field(
        default=10,
        description="Max login/register attempts per email hash per minute",
    )
    default_daily_intellisense_limit: int = Field(default=2000)
    default_monthly_intellisense_limit: int = Field(default=50000)
    default_intellisense_rate_limit_per_minute: int = Field(default=60)
    default_daily_package_ops_limit: int = Field(default=100)
    default_monthly_package_ops_limit: int = Field(default=2000)
    default_package_ops_rate_limit_per_minute: int = Field(default=20)

    # Security / retention
    max_request_body_bytes: int = Field(
        default=262144,
        description="Maximum allowed request body size in bytes",
    )
    retain_source_code: bool = Field(
        default=False,
        description="Store source code and stdin for developer submissions",
    )
    api_key_prefix: str = Field(
        default="btc_live_",
        description="Prefix for externally issued client API keys",
    )

    # CORS Configuration (comma-separated or JSON list in env)
    cors_origins: Annotated[List[str], NoDecode] = Field(
        default=["http://localhost:5173", "http://localhost:3000"],
        description="Allowed CORS origins for frontend integration",
    )

    # Polling Configuration
    polling_timeout: int = Field(
        default=30,
        description="Maximum time in seconds to wait for submission completion",
    )
    polling_interval: float = Field(
        default=1.0,
        description="Time in seconds between polling attempts",
    )

    # Language server / IntelliSense
    lsp_enabled: bool = Field(
        default=True,
        description="Enable Pyright IntelliSense WebSocket gateway",
    )
    lsp_max_sessions_per_user: int = Field(default=3)
    lsp_ticket_ttl_seconds: int = Field(default=120)
    pyright_langserver_bin: str = Field(
        default="",
        description="Optional absolute path to pyright-langserver binary",
    )
    language_server_url: str = Field(
        default="",
        description="Internal language-server health base URL (not public)",
    )
    package_service_url: str = Field(
        default="",
        description="Internal package-worker coordination URL (optional)",
    )

    # Enhanced Python executor (isolated service; not Judge0)
    enhanced_python_url: str = Field(
        default="http://enhanced-python:8090",
        description="Internal base URL for the Enhanced Python executor",
    )
    enhanced_python_enabled: bool = Field(
        default=False,
        description="Enable routing to Enhanced Python executor (trusted local/staging)",
    )

    # Application Redis (never share with Judge0 Redis)
    redis_host: str = Field(default="", description="Application Redis host")
    redis_port: int = Field(default=6379, description="Application Redis port")
    redis_password: str = Field(default="", description="Application Redis password")
    redis_db: int = Field(default=0, description="Application Redis DB index")

    # TLS for managed MySQL (future RDS)
    db_ssl_ca: str = Field(default="", description="Path to TLS CA for MySQL")
    db_connect_timeout: int = Field(default=10, description="MySQL connect timeout seconds")

    # Application Configuration
    app_title: str = Field(
        default="Compiler Backend API",
        description="Application title",
    )
    app_version: str = Field(
        default="1.0.0",
        description="Application version",
    )
    enable_api_docs: bool = Field(
        default=True,
        description=(
            "Serve /docs, /redoc, /openapi.json and /docs-assets. "
            "Set false in locked-down production environments."
        ),
    )
    log_level: str = Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)",
    )

    model_config = SettingsConfigDict(
        env_file=_settings_env_file(),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        """Parse CORS origins from comma-separated string or list."""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v):
        """Validate log level is a valid Python logging level."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        v_upper = v.upper()
        if v_upper not in valid_levels:
            raise ValueError(f"log_level must be one of {valid_levels}")
        return v_upper

    @property
    def database_url(self) -> str:
        """SQLAlchemy MySQL connection URL."""
        password = quote_plus(self.db_password)
        return (
            f"mysql+pymysql://{self.db_user}:{password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
        )


@lru_cache
def get_settings() -> Settings:
    cfg = Settings()
    # Containers must never silently fall back to localhost (host .env default).
    if os.getenv("RUNNING_IN_DOCKER", "").strip() in {"1", "true", "yes"}:
        if cfg.db_host in {"", "localhost", "127.0.0.1"}:
            raise RuntimeError(
                "DB_HOST must be the Compose MySQL service name (e.g. 'mysql') "
                f"when RUNNING_IN_DOCKER=1; got {cfg.db_host!r}"
            )
    return cfg


# Global settings instance
settings = get_settings()
