from app.schemas.agent_evaluation import AgentProviderInfo
from app.services.agents.base import (
    BaseCodingAgentAdapter,
    UnsupportedAgentProviderError,
)
from app.services.agents.gemini_adapter import GeminiCodingAgentAdapter

_ADAPTER_REGISTRY: dict[str, type[BaseCodingAgentAdapter]] = {
    GeminiCodingAgentAdapter.provider_name: GeminiCodingAgentAdapter,
}


def register_agent_adapter(adapter_cls: type[BaseCodingAgentAdapter]) -> None:
    """Register a coding agent provider adapter."""
    _ADAPTER_REGISTRY[adapter_cls.provider_name.lower()] = adapter_cls


def get_agent_adapter(
    provider: str, model_name: str | None = None
) -> BaseCodingAgentAdapter:
    """Instantiate a registered coding agent adapter by provider key."""
    cls = _ADAPTER_REGISTRY.get(provider.lower().strip())
    if cls is None:
        supported = ", ".join(sorted(_ADAPTER_REGISTRY.keys()))
        raise UnsupportedAgentProviderError(
            f"Unsupported agent provider '{provider}'. Supported providers: {supported}"
        )
    return cls(model_name=model_name)


def list_agent_providers() -> list[AgentProviderInfo]:
    """Return metadata for all registered coding agent providers."""
    return [
        AgentProviderInfo(
            provider=cls.provider_name,
            display_name=cls.display_name,
            default_model=cls.default_model,
        )
        for cls in _ADAPTER_REGISTRY.values()
    ]
