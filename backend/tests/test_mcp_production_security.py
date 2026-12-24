from pydantic import SecretStr

from app.config import Settings
from app.mcp.server import create_mcp_server


def test_production_mcp_security_allows_only_configured_public_host_and_origin() -> None:
    settings = Settings(
        _env_file=None,
        app_env="production",
        database_url="postgresql+psycopg://user:pass@neon.example/db?sslmode=require",
        frontend_origin="https://twiggy-zeta.vercel.app",
        mcp_url="https://twiggy-uop5.onrender.com/mcp",
        jwt_secret=SecretStr("x" * 32),
        llm_model="openai/gpt-oss-20b",
        llm_api_key=SecretStr("test-provider-key"),
    )

    server = create_mcp_server(settings)

    assert server.settings.host == "0.0.0.0"
    assert server.settings.transport_security is not None
    assert server.settings.transport_security.enable_dns_rebinding_protection is True
    assert server.settings.transport_security.allowed_hosts == ["twiggy-uop5.onrender.com"]
    assert server.settings.transport_security.allowed_origins == [
        "https://twiggy-zeta.vercel.app"
    ]
