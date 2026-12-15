from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

ROOT_DIR = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "CRUZA API"
    app_version: str = "0.1.0"
    app_env: str = "development"

    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://localhost",
        "capacitor://localhost",
        "http://localhost",
    ]

    db_host: str = "127.0.0.1"
    db_port: int = 55432

    postgres_db: str = "cruza_dev"
    cruza_app_user: str = "cruza_app"
    cruza_app_password: SecretStr
    cruza_driver_token_secret: SecretStr = SecretStr("")

    @property
    def database_url(self) -> URL:
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.cruza_app_user,
            password=self.cruza_app_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
