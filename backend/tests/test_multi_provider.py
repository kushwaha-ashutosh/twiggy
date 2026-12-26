from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from pydantic import SecretStr

from app.agent import orchestrator
from app.agent.orchestrator import _run_provider_with_fallback
from app.agent.provider import GEMINI_BASE_URL, fallback_provider_spec, primary_provider_spec
from app.config import Settings


def settings_with_fallback(**overrides) -> Settings:
    values = {
        "_env_file": None,
        "llm_provider": "groq",
        "llm_model": "openai/gpt-oss-20b",
        "llm_api_key": SecretStr("groq-test-key"),
        "llm_fallback_enabled": True,
        "llm_fallback_provider": "gemini",
        "llm_fallback_model": "gemini-test-model",
        "llm_fallback_api_key": SecretStr("gemini-test-key"),
        "llm_fallback_base_url": GEMINI_BASE_URL,
        "llm_provider_cooldown_seconds": 0,
        "llm_provider_timeout_seconds": 1,
        "llm_turn_timeout_seconds": 2,
    }
    values.update(overrides)
    return Settings(**values)


@pytest.fixture(autouse=True)
def clear_provider_cooldowns():
    with orchestrator._PROVIDER_COOLDOWN_LOCK:
        orchestrator._PROVIDER_COOLDOWNS.clear()
    yield
    with orchestrator._PROVIDER_COOLDOWN_LOCK:
        orchestrator._PROVIDER_COOLDOWNS.clear()


def test_gemini_is_configurable_but_fallback_is_disabled_by_default():
    settings = Settings(
        _env_file=None,
        llm_provider="groq",
        llm_model="openai/gpt-oss-20b",
        llm_api_key=SecretStr("groq-test-key"),
    )

    assert settings.llm_fallback_enabled is False
    assert primary_provider_spec(settings).base_url == "https://api.groq.com/openai/v1"
    assert fallback_provider_spec(settings) is None


def test_gemini_uses_the_official_openai_compatible_endpoint():
    spec = fallback_provider_spec(settings_with_fallback())

    assert spec is not None
    assert spec.name == "gemini"
    assert spec.model == "gemini-test-model"
    assert spec.base_url == GEMINI_BASE_URL


def test_provider_trace_is_sanitized_metadata_only():
    settings = settings_with_fallback()
    spec = fallback_provider_spec(settings)
    assert spec is not None
    traces: list[dict[str, object]] = []

    trace = orchestrator._begin_provider_trace(traces, spec, "groq:PROVIDER_TIMEOUT")
    orchestrator._finish_provider_trace(trace, outcome="success")

    assert traces == [
        {
            "trace_type": "provider",
            "provider": "gemini",
            "model": "gemini-test-model",
            "fallback_reason": "groq:PROVIDER_TIMEOUT",
            "outcome": "success",
            "latency_ms": traces[0]["latency_ms"],
        }
    ]
    assert "api_key" not in str(traces).lower()


class Status429(Exception):
    status_code = 429


class Status503(Exception):
    status_code = 503


def test_retry_after_header_is_bounded_and_parsed():
    exc = Status429()
    exc.response = SimpleNamespace(headers={"Retry-After": "17"})

    assert orchestrator._retry_after_seconds(exc) == 17


@pytest.mark.asyncio
async def test_rate_limit_falls_back_once_and_records_reason():
    settings = settings_with_fallback()
    specs = [primary_provider_spec(settings), fallback_provider_spec(settings)]
    providers = [spec for spec in specs if spec is not None]
    calls: list[tuple[str, str | None]] = []

    async def fake_attempt(**kwargs):
        provider = kwargs["provider"]
        calls.append((provider.name, kwargs["fallback_reason"]))
        if len(calls) == 1:
            raise Status429()
        return "Gemini result grounded in MCP data"

    traces: list[dict[str, object]] = []
    execution = await _run_provider_with_fallback(
        providers=providers,
        traces=traces,
        settings=settings,
        run_attempt=fake_attempt,
        token="synthetic-token",
        history=[],
        profile={},
    )

    assert execution.content == "Gemini result grounded in MCP data"
    assert execution.provider is not None and execution.provider.name == "gemini"
    assert calls == [("groq", None), ("gemini", "groq:PROVIDER_RATE_LIMITED")]


@pytest.mark.asyncio
async def test_mocked_gemini_stream_uses_agents_and_authenticated_mcp(
    monkeypatch: pytest.MonkeyPatch,
):
    settings = settings_with_fallback()
    spec = fallback_provider_spec(settings)
    assert spec is not None
    captured: dict[str, object] = {}

    class FakeMCPServer:
        def __init__(self, **kwargs):
            captured["mcp"] = kwargs

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

    class FakeClient:
        def __init__(self, **kwargs):
            captured["client"] = kwargs

    class FakeResult:
        final_output = "Gemini streamed response"

        async def stream_events(self):
            if False:
                yield None

    monkeypatch.setattr("app.agent.orchestrator.MCPServerStreamableHttp", FakeMCPServer)
    monkeypatch.setattr("app.agent.orchestrator.AsyncOpenAI", FakeClient)
    monkeypatch.setattr("app.agent.orchestrator.OpenAIChatCompletionsModel", lambda **_: object())
    monkeypatch.setattr("app.agent.orchestrator.Agent", lambda **_: object())
    monkeypatch.setattr(
        "app.agent.orchestrator.Runner.run_streamed",
        lambda *_args, **_kwargs: FakeResult(),
    )

    traces: list[dict[str, object]] = []
    result = await orchestrator._run_provider_attempt(
        provider=spec,
        fallback_reason="groq:PROVIDER_RATE_LIMITED",
        token="synthetic-token",
        history=[],
        profile={"city": "Bengaluru", "diet": "veg", "allergens": [], "budget": "500"},
        settings=settings,
        traces=traces,
    )

    assert result == "Gemini streamed response"
    assert captured["client"]["base_url"] == GEMINI_BASE_URL
    assert captured["mcp"]["params"]["headers"] == {"Authorization": "Bearer synthetic-token"}
    assert traces[0]["provider"] == "gemini"
    assert traces[0]["outcome"] == "success"


@pytest.mark.asyncio
async def test_timeout_falls_back_once():
    settings = settings_with_fallback()
    providers = [primary_provider_spec(settings), fallback_provider_spec(settings)]
    calls: list[str] = []

    async def fake_attempt(**kwargs):
        calls.append(kwargs["provider"].name)
        if len(calls) == 1:
            raise asyncio.TimeoutError()
        return "fallback success"

    execution = await _run_provider_with_fallback(
        providers=[spec for spec in providers if spec is not None],
        traces=[],
        settings=settings,
        run_attempt=fake_attempt,
        token="synthetic-token",
        history=[],
        profile={},
    )

    assert execution.content == "fallback success"
    assert calls == ["groq", "gemini"]


@pytest.mark.asyncio
async def test_rate_limited_provider_is_skipped_during_cooldown():
    settings = settings_with_fallback(llm_provider_cooldown_seconds=60)
    providers = [primary_provider_spec(settings), fallback_provider_spec(settings)]
    primary = providers[0]
    assert primary is not None
    orchestrator._mark_provider_cooldown(primary.name, 60)
    calls: list[tuple[str, str | None]] = []

    async def fake_attempt(**kwargs):
        calls.append((kwargs["provider"].name, kwargs["fallback_reason"]))
        return "fallback success"

    execution = await _run_provider_with_fallback(
        providers=[spec for spec in providers if spec is not None],
        traces=[],
        settings=settings,
        run_attempt=fake_attempt,
        token="synthetic-token",
        history=[],
        profile={},
    )

    assert execution.content == "fallback success"
    assert calls == [("gemini", "groq:cooldown")]


@pytest.mark.asyncio
async def test_successful_cart_mutation_prevents_provider_replay():
    settings = settings_with_fallback()
    providers = [primary_provider_spec(settings), fallback_provider_spec(settings)]
    calls: list[str] = []

    async def fake_attempt(**kwargs):
        calls.append(kwargs["provider"].name)
        raise Status503()

    traces = [
        {
            "tool_name": "add_to_cart",
            "result": {"structuredContent": {"cart_id": "cart-1", "total": 343}},
        }
    ]
    execution = await _run_provider_with_fallback(
        providers=[spec for spec in providers if spec is not None],
        traces=traces,
        settings=settings,
        run_attempt=fake_attempt,
        token="synthetic-token",
        history=[],
        profile={},
    )

    assert execution.content is None
    assert execution.error_code == "PROVIDER_UNAVAILABLE"
    assert calls == ["groq"]


@pytest.mark.asyncio
async def test_successful_order_prevents_provider_replay():
    settings = settings_with_fallback()
    providers = [primary_provider_spec(settings), fallback_provider_spec(settings)]
    calls: list[str] = []

    async def fake_attempt(**kwargs):
        calls.append(kwargs["provider"].name)
        raise Status429()

    traces = [
        {
            "tool_name": "place_order",
            "result": {"structuredContent": {"order_id": "order-1", "status": "PLACED"}},
        }
    ]
    execution = await _run_provider_with_fallback(
        providers=[spec for spec in providers if spec is not None],
        traces=traces,
        settings=settings,
        run_attempt=fake_attempt,
        token="synthetic-token",
        history=[],
        profile={},
    )

    assert execution.content is None
    assert execution.error_code == "PROVIDER_RATE_LIMITED"
    assert calls == ["groq"]


@pytest.mark.asyncio
async def test_both_provider_failures_return_controlled_error():
    settings = settings_with_fallback()
    providers = [primary_provider_spec(settings), fallback_provider_spec(settings)]
    calls: list[str] = []

    async def fake_attempt(**kwargs):
        calls.append(kwargs["provider"].name)
        raise Status503()

    execution = await _run_provider_with_fallback(
        providers=[spec for spec in providers if spec is not None],
        traces=[],
        settings=settings,
        run_attempt=fake_attempt,
        token="synthetic-token",
        history=[],
        profile={},
    )

    assert execution.content is None
    assert execution.error_code == "PROVIDER_UNAVAILABLE"
    assert calls == ["groq", "gemini"]
