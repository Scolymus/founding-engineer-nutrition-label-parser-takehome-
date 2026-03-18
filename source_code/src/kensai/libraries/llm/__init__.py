from .base import BaseProvider
from .exceptions import (
    LlmBaseModelValidationError,
    LlmEmptyResponseError,
    LlmException,
    LlmMaxTokensError,
    LlmModelNotSupportedError,
    LlmProviderNotInitializedError,
)
from .providers.anthropic import AnthropicProvider
from .providers.openai import OpenAIProvider
from .providers.qwen import QwenProvider
from ...schemas import (
    LlmChatMessage,
    LlmMessageRole,
    LlmModel,
    LlmModelAnthropic,
    LlmModelOpenAI,
    LlmModelQwen,
    LlmProvider,
    LlmRequestOptions,
    LlmResponse,
)


class LlmProviders:
    """Container for LLM provider clients.

    Call LlmProviders.initialize() once at startup (e.g. FastAPI lifespan).
    Then use get_for_model() to retrieve the right provider for a given model.
    """

    anthropic: AnthropicProvider | None = None
    openai: OpenAIProvider | None = None
    qwen: QwenProvider | None = None

    @classmethod
    def initialize(
        cls,
        anthropic_api_key: str | None = None,
        openai_api_key: str | None = None,
        qwen_base_url: str | None = None,
        config: LlmRequestOptions | None = None,
    ) -> None:
        if anthropic_api_key:
            cls.anthropic = AnthropicProvider(api_key=anthropic_api_key, config=config)
        if openai_api_key:
            cls.openai = OpenAIProvider(api_key=openai_api_key, config=config)
        if qwen_base_url:
            cls.qwen = QwenProvider(base_url=qwen_base_url, config=config)

    @classmethod
    def get_for_model(cls, model: LlmModel) -> BaseProvider:
        if isinstance(model, LlmModelAnthropic):
            if cls.anthropic is None:
                raise LlmProviderNotInitializedError("Anthropic provider not initialized")
            return cls.anthropic
        if isinstance(model, LlmModelOpenAI):
            if cls.openai is None:
                raise LlmProviderNotInitializedError("OpenAI provider not initialized")
            return cls.openai
        if isinstance(model, LlmModelQwen):
            if cls.qwen is None:
                raise LlmProviderNotInitializedError("Qwen provider not initialized")
            return cls.qwen
        raise LlmModelNotSupportedError(f"Model {model.value} is not supported by any provider.")


__all__ = [
    "LlmProviders",
    "BaseProvider",
    "LlmException",
    "LlmModelNotSupportedError",
    "LlmProviderNotInitializedError",
    "LlmBaseModelValidationError",
    "LlmEmptyResponseError",
    "LlmMaxTokensError",
    "LlmChatMessage",
    "LlmMessageRole",
    "LlmModel",
    "LlmModelAnthropic",
    "LlmModelOpenAI",
    "LlmModelQwen",
    "LlmProvider",
    "LlmRequestOptions",
    "LlmResponse",
]
