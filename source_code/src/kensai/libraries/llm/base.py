"""Base provider for LLM interactions.

Simplified from the original library for this take-home. What is
intentionally left out:

- Retry logic: the original library exposed a @with_retry decorator wrapping each
  provider call with exponential backoff and jitter, catching RateLimitError and
  APIConnectionError. Retry policy (max attempts, base delay, cap) was configurable
  via LlmRequestOptions. Production code should reinstate this.
- Synchronous variants (create_sync, stream_sync): useful for scripts or Celery
  workers that run outside an async event loop — same logic, swap await for blocking
  calls.
- Streaming (stream / stream_sync): yields token chunks as they arrive, useful for
  interactive UIs. Async variant returns AsyncGenerator[str, None].
"""

import json
from abc import ABC, abstractmethod
from typing import ClassVar

from pydantic import BaseModel, ValidationError

from .exceptions import LlmBaseModelValidationError
from ...schemas import LlmChatMessage, LlmModel, LlmRequestOptions, LlmResponse


class BaseProvider(ABC):
    """Base class for all LLM providers."""

    LLM_MODEL_CLASS: ClassVar[type[LlmModel]]

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        config: LlmRequestOptions | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.default_options = config or LlmRequestOptions()
        self._init_client()

    @abstractmethod
    def _init_client(self) -> None:
        """Initialise the provider's API client."""

    def _merge_options(self, options: LlmRequestOptions | None = None) -> LlmRequestOptions:
        if not options:
            return self.default_options
        return self.default_options.model_copy(update=options.model_dump(exclude_unset=True))

    @abstractmethod
    async def create(
        self,
        messages: list[LlmChatMessage],
        model: LlmModel,
        options: LlmRequestOptions,
        output_schema: type[BaseModel] | None = None,
    ) -> LlmResponse: ...

    def _format_messages(self, messages: list[LlmChatMessage]) -> list[dict[str, str]]:
        return [msg.to_dict() for msg in messages]

    def _convert_to_pydantic_model(
        self, content: str, output_schema: type[BaseModel] | None
    ) -> BaseModel | str:
        try:
            result = self._sanitize_result(content)
            if not output_schema:
                return result
            return output_schema.model_validate_json(result)
        except (ValidationError, json.JSONDecodeError) as e:
            raise LlmBaseModelValidationError(
                f"Failed to parse structured output. Output was: {content}"
            ) from e

    def _sanitize_result(self, result: str | BaseModel | dict) -> str:
        if isinstance(result, BaseModel):
            return result.model_dump_json()
        if isinstance(result, dict):
            return json.dumps(result)
        if result.startswith("```json"):
            result = result.replace("```json", "", 1)
            if result.endswith("```"):
                result = result[:-3]
        elif result.startswith("```"):
            result = result.replace("```", "", 1)
            if result.endswith("```"):
                result = result[:-3]
        return result.strip()
