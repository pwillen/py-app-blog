from pathlib import Path

from pydantic import SecretStr, field_validator, Field
from pydantic_settings import BaseSettings

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class AppSettings(
    BaseSettings, env_file=PROJECT_ROOT / ".env", extra="ignore", case_sensitive=False
):
    django_secret_key: SecretStr
    debug: bool = True
    secure_ssl_redirect: bool = False
    session_cookie_secure: bool = False
    csrf_cookie_secure: bool = False

    secure_proxy_ssl_header: tuple[str, str] | None = None
    secure_hsts_seconds: int = 0

    allowed_hosts: list[str] = Field(default_factory=lambda: ["localhost", "127.0.0.1"])
    tmdb_read_only_access_token: SecretStr


app_settings = AppSettings()


class DBSettings(
    BaseSettings, env_file=PROJECT_ROOT / ".env", extra="ignore", case_sensitive=False
):
    db_host: str = "localhost"
    db_port: int = 5432


class PostgresSettings(DBSettings):
    postgres_db: str = "purple_static"
    postgres_user: str = "postgres"
    postgres_password: SecretStr


postgres_settings = PostgresSettings()