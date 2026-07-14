"""AI provider abstraction and test implementations."""

from dataclasses import dataclass, field
from typing import Any, Protocol

from django.conf import settings

from apps.ai_generation.prompts import PromptRequest


class AIProviderError(Exception):
    """Base provider error."""


class AIProviderDisabled(AIProviderError):
    """Raised when AI generation is not configured."""


class AIProviderConfigurationError(AIProviderError):
    """Raised when provider settings are incomplete."""


@dataclass(frozen=True)
class ProviderResponse:
    payload: dict[str, Any]
    provider_name: str
    usage: dict[str, Any] = field(default_factory=dict)


class AIProvider(Protocol):
    name: str

    def generate(self, prompt: PromptRequest) -> ProviderResponse:
        """Generate structured output for a prompt."""


class DisabledAIProvider:
    name = "disabled"

    def generate(self, prompt: PromptRequest) -> ProviderResponse:
        raise AIProviderDisabled("AI generation is disabled.")


class FakeAIProvider:
    name = "fake"

    def __init__(self, payload: dict[str, Any], usage: dict[str, Any] | None = None):
        self.payload = payload
        self.usage = usage or {}
        self.prompts: list[PromptRequest] = []

    def generate(self, prompt: PromptRequest) -> ProviderResponse:
        self.prompts.append(prompt)
        return ProviderResponse(
            payload=self.payload,
            provider_name=self.name,
            usage=self.usage,
        )


def get_ai_provider() -> AIProvider:
    provider_name = getattr(settings, "AI_GENERATION_PROVIDER", "disabled")
    if provider_name == "disabled":
        return DisabledAIProvider()
    if not getattr(settings, "AI_PROVIDER_API_KEY", ""):
        raise AIProviderConfigurationError(
            f"AI provider {provider_name} requires AI_PROVIDER_API_KEY."
        )
    raise AIProviderError(f"Unknown AI provider: {provider_name}")
