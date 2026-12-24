from __future__ import annotations

from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version

from app.config import Settings, get_settings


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


def check_llm_provider(settings: Settings | None = None) -> ProviderCheck:
    current = settings or get_settings()
    installed = {
        "openai-agents": _package_version("openai-agents"),
        "mcp": _package_version("mcp"),
        "groq": _package_version("groq"),
    }
    if current.llm_api_key is None or not current.llm_api_key.get_secret_value().strip():
        return ProviderCheck(
            status="BLOCKED",
            provider=current.llm_provider,
            model=current.llm_model,
            installed_versions=installed,
            reason="LLM_API_KEY is not configured.",
        )
    if current.llm_provider.lower() != "groq":
        return ProviderCheck(
            status="BLOCKED",
            provider=current.llm_provider,
            model=current.llm_model,
            installed_versions=installed,
            reason="Only the configured Groq OpenAI-compatible adapter is implemented in Stage 2B.",
        )
    if not current.llm_model:
        return ProviderCheck(
            status="BLOCKED",
            provider=current.llm_provider,
            model=current.llm_model,
            installed_versions=installed,
            reason="LLM_MODEL is not configured.",
        )
    return ProviderCheck(
        status="READY",
        provider=current.llm_provider,
        model=current.llm_model,
        installed_versions=installed,
    )


__all__ = ["ProviderCheck", "check_llm_provider"]
