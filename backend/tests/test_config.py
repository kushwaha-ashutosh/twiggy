import pytest
from pydantic import SecretStr

from app.config import Settings


def test_production_configuration_requires_safe_external_values() -> None:
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(_env_file=None, app_env="production")


def test_production_configuration_accepts_deployment_values() -> None:
    settings = Settings(
        _env_file=None,
        app_env="production",
        database_url="postgresql+psycopg://user:pass@neon.example/db?sslmode=require",
        frontend_origin="https://twiggy.example",
        mcp_url="https://api.twiggy.example/mcp",
        jwt_secret=SecretStr("x" * 32),
        llm_model="openai/gpt-oss-20b",
        llm_api_key=SecretStr("test-provider-key"),
    )

    assert settings.docs_enabled is False
