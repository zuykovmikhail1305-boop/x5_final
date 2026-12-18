from functools import lru_cache
from pathlib import Path

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "booking"
    postgres_db: str = "booking"
    postgres_password: SecretStr
    calendar_base_url: AnyHttpUrl = "http://localhost:9000"
    calendar_cache_seconds: int = Field(default=3600, gt=0)
    sweep_seconds: float = Field(default=5, gt=0)

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def settings() -> Settings:
    directory = Path("/run/credentials")
    return Settings(_secrets_dir=directory if directory.exists() else None)
