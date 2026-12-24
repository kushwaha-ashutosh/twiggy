from __future__ import annotations

from types import SimpleNamespace

import pytest
from pydantic import SecretStr

from app.agent.basic_genie import run_basic_genie
from app.agent.provider import check_llm_provider
from app.config import Settings


def test_real_provider_check_is_blocked_without_api_key() -> None:
    result = check_llm_provider(Settings(llm_api_key=None))

    assert result.status == "BLOCKED"
    assert result.reason == "LLM_API_KEY is not configured."
    assert "key" not in str(result.installed_versions).lower()


@pytest.mark.asyncio
async def test_mocked_read_only_genie_uses_only_discovery_tools(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeMCPServer:
        def __init__(self, **_kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args) -> None:
            return None

        async def list_tools(self):
            return [
                SimpleNamespace(name="search_restaurants"),
                SimpleNamespace(name="get_menu"),
                SimpleNamespace(name="add_to_cart"),
                SimpleNamespace(name="view_cart"),
                SimpleNamespace(name="preview_order"),
                SimpleNamespace(name="place_order"),
                SimpleNamespace(name="track_order"),
                SimpleNamespace(name="cancel_order"),
            ]

    class FakeModel:
        def __init__(self, **_kwargs) -> None:
            pass

    async def fake_run(*_args, **_kwargs):
        return SimpleNamespace(final_output="mocked discovery result")

    captured: dict[str, object] = {}

    def fake_agent(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace()

    monkeypatch.setattr("app.agent.basic_genie.MCPServerStreamableHttp", FakeMCPServer)
    monkeypatch.setattr("app.agent.basic_genie.OpenAIChatCompletionsModel", FakeModel)
    monkeypatch.setattr("app.agent.basic_genie.Agent", fake_agent)
    monkeypatch.setattr("app.agent.basic_genie.Runner.run", fake_run)

    settings = Settings(
        llm_provider="groq",
        llm_model="mock-model",
        llm_api_key=SecretStr("mock-only"),
        mcp_url="http://127.0.0.1:8000/mcp",
    )
    result = await run_basic_genie(
        prompt="Find vegetarian food", token="test-token", settings=settings
    )

    assert result.status == "PASSED"
    assert result.mcp_tools == (
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    )
    assert result.final_output == "mocked discovery result"
    assert len(captured["mcp_servers"]) == 1
