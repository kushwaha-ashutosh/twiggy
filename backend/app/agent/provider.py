from __future__ import annotations

from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from typing import Final

from app.config import Settings, get_settings

GROQ_BASE_URL: Final = "https://api.groq.com/openai/v1"
GEMINI_BASE_URL: Final = "https://generativelanguage.googleapis.com/v1beta/openai/"


@dataclass(frozen=True)
class ProviderSpec:
    """Configuration for one OpenAI-compatible provider attempt."""

    name: str
    model: str
    api_key: str
    base_url: str
    role: str


@dataclass(frozen=True)
class ProviderCheck:
    status: str
    provider: str
    model: str | None
    installed_versions: dict[str, str]
    reason: str | None = None


def _package_version(name: str) -> str:
    try:
        return version(name)
    except PackageNotFoundError:
        return "not-installed"


def default_base_url(provider: str) -> str | None:
    normalized = provider.strip().lower()
    if normalized == "groq":
        return GROQ_BASE_URL
    if normalized == "gemini":
        return GEMINI_BASE_URL
    return None


def _installed_versions() -> dict[str, str]:
    return {
        "openai-agents": _package_version("openai-agents"),
        "mcp": _package_version("mcp"),
        "groq": _package_version("groq"),
        "openai": _package_version("openai"),
    }


def _provider_check(
    *,
    provider: str,
    model: str | None,
    api_key: str | None,
    base_url: str | None,
    installed: dict[str, str],
) -> ProviderCheck:
    if not provider.strip():
        return ProviderCheck(
            status="BLOCKED",
            provider=provider,
            model=model,
            installed_versions=installed,
            reason="LLM provider is not configured.",
        )
    if not api_key or not api_key.strip():
        return ProviderCheck(
            status="BLOCKED",
            provider=provider,
            model=model,
            installed_versions=installed,
            reason="Provider API key is not configured.",
        )
    if not model or not model.strip():
        return ProviderCheck(
            status="BLOCKED",
            provider=provider,
            model=model,
            installed_versions=installed,
            reason="LLM model is not configured.",
        )
    if not base_url:
        return ProviderCheck(
            status="BLOCKED",
            provider=provider,
            model=model,
            installed_versions=installed,
            reason="Provider base URL is not configured.",
        )
    return ProviderCheck(
        status="READY",
        provider=provider,
        model=model,
        installed_versions=installed,
    )


def check_llm_provider(settings: Settings | None = None) -> ProviderCheck:
    current = settings or get_settings()
    provider = current.llm_provider.strip().lower()
    installed = _installed_versions()
    if current.llm_api_key is None or not current.llm_api_key.get_secret_value().strip():
        return ProviderCheck(
            status="BLOCKED",
            provider=current.llm_provider,
            model=current.llm_model,
            installed_versions=installed,
            reason="LLM_API_KEY is not configured.",
        )
    return _provider_check(
        provider=current.llm_provider,
        model=current.llm_model,
        api_key=(current.llm_api_key.get_secret_value() if current.llm_api_key else None),
        base_url=current.llm_base_url or default_base_url(provider),
        installed=installed,
    )


def primary_provider_spec(settings: Settings | None = None) -> ProviderSpec | None:
    current = settings or get_settings()
    if not current.llm_model or not current.llm_api_key:
        return None
    api_key = current.llm_api_key.get_secret_value().strip()
    base_url = current.llm_base_url or default_base_url(current.llm_provider)
    if not api_key or not base_url:
        return None
    return ProviderSpec(
        name=current.llm_provider.strip().lower(),
        model=current.llm_model.strip(),
        api_key=api_key,
        base_url=base_url,
        role="primary",
    )


def fallback_provider_spec(settings: Settings | None = None) -> ProviderSpec | None:
    current = settings or get_settings()
    if not current.llm_fallback_enabled:
        return None
    if not current.llm_fallback_model or not current.llm_fallback_api_key:
        return None
    api_key = current.llm_fallback_api_key.get_secret_value().strip()
    base_url = current.llm_fallback_base_url or default_base_url(current.llm_fallback_provider)
    if not api_key or not base_url:
        return None
    return ProviderSpec(
        name=current.llm_fallback_provider.strip().lower(),
        model=current.llm_fallback_model.strip(),
        api_key=api_key,
        base_url=base_url,
        role="fallback",
    )


__all__ = [
    "GEMINI_BASE_URL",
    "GROQ_BASE_URL",
    "ProviderCheck",
    "ProviderSpec",
    "check_llm_provider",
    "default_base_url",
    "fallback_provider_spec",
    "primary_provider_spec",
]
