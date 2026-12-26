from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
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
    llm_base_url: str | None = None
    llm_fallback_enabled: bool = False
    llm_fallback_provider: str = "gemini"
    llm_fallback_model: str | None = None
    llm_fallback_api_key: SecretStr | None = None
    llm_fallback_base_url: str | None = None
    llm_provider_timeout_seconds: float = Field(default=15.0, gt=0, le=60)
    llm_turn_timeout_seconds: float = Field(default=30.0, gt=0, le=120)
    llm_provider_cooldown_seconds: float = Field(default=30.0, ge=0, le=300)
    mcp_url: str = "http://localhost:8000/mcp"

    @model_validator(mode="after")
    def validate_production_configuration(self) -> "Settings":
        """Fail closed when a production deployment is missing safe settings."""
        if self.app_env != "production":
            return self

        errors: list[str] = []
        if not self.jwt_secret or len(self.jwt_secret.get_secret_value()) < 32:
            errors.append("JWT_SECRET must be at least 32 characters")
        if "localhost" in self.database_url or "127.0.0.1" in self.database_url:
            errors.append("DATABASE_URL must point to the production database")
        if not self.frontend_origin.startswith("https://"):
            errors.append("FRONTEND_ORIGIN must be an HTTPS origin")
        if not self.mcp_url.startswith("https://"):
            errors.append("MCP_URL must be an HTTPS URL")
        if not self.llm_model:
            errors.append("LLM_MODEL is required")
        if not self.llm_api_key or not self.llm_api_key.get_secret_value():
            errors.append("LLM_API_KEY is required")
        if self.llm_fallback_enabled:
            if not self.llm_fallback_provider.strip():
                errors.append("LLM_FALLBACK_PROVIDER is required when fallback is enabled")
            if not self.llm_fallback_model:
                errors.append("LLM_FALLBACK_MODEL is required when fallback is enabled")
            if not self.llm_fallback_api_key or not self.llm_fallback_api_key.get_secret_value():
                errors.append("LLM_FALLBACK_API_KEY is required when fallback is enabled")
            if not self.llm_fallback_base_url:
                errors.append("LLM_FALLBACK_BASE_URL is required when fallback is enabled")
        if errors:
            raise ValueError("Invalid production configuration: " + "; ".join(errors))
        return self

    @property
    def docs_enabled(self) -> bool:
        return self.app_env != "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
