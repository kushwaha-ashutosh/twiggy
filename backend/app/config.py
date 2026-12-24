from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Twiggy Genie"
    app_env: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+psycopg://twiggy:twiggy@localhost:55432/twiggy"
    frontend_origin: str = "http://localhost:5173"
    mcp_path: str = "/mcp"
    jwt_secret: SecretStr | None = None
    jwt_issuer: str = "twiggy-genie"
    jwt_audience: str = "twiggy-genie-client"
    jwt_ttl_minutes: int = 30
    llm_provider: str = "groq"
    llm_model: str | None = None
    llm_api_key: SecretStr | None = None
    mcp_url: str = "http://localhost:8000/mcp"

    @property
    def docs_enabled(self) -> bool:
        return self.app_env != "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
