"""Qwen provider — local Ollama-served Qwen models via OpenAI-compatible API."""

from typing import Any, ClassVar

from openai import AsyncOpenAI, OpenAI
from pydantic import BaseModel

from kensai.core import logger
from ....schemas import LlmChatMessage, LlmModel, LlmModelQwen, LlmRequestOptions, LlmResponse
from ..exceptions import LlmEmptyResponseError
from ..utils import check_model
from .openai import OpenAIProvider


class QwenProvider(OpenAIProvider):
    """Provider for Qwen models running locally via Ollama.

    Ollama's OpenAI-compatible API does not support the beta `.parse()` endpoint,
    so this provider overrides `create` to use `.create()` and falls back to
    manual JSON parsing via `_convert_to_pydantic_model`.
    """

    LLM_MODEL_CLASS: ClassVar[type[LlmModel]] = LlmModelQwen

    def _init_client(self) -> None:
        if not self.base_url:
            raise ValueError("Qwen base URL not available (set QWEN_BASE_URL)")
        # Ollama requires a non-empty api_key string but does not validate it
        self.client = OpenAI(api_key="ollama", base_url=self.base_url)
        self.async_client = AsyncOpenAI(api_key="ollama", base_url=self.base_url)

    @check_model()
    async def create(
        self,
        messages: list[LlmChatMessage],
        model: LlmModel,
        options: LlmRequestOptions,
        output_schema: type[BaseModel] | None = None,
    ) -> LlmResponse:
        logger.info(f"Calling QwenProvider with model: {model.value}")
        api_messages, api_params = self._prepare_client_params(messages, model, options)
        extra: dict[str, Any] = {}
        if output_schema:
            extra["response_format"] = {"type": "json_object"}
        response = await self.async_client.chat.completions.create(
            model=model.value,
            messages=api_messages,
            **api_params,
            **extra,
        )
        if (
            not response.choices
            or not response.choices[0].message
            or not response.choices[0].message.content
        ):
            raise LlmEmptyResponseError("No content returned from Qwen")
        content = response.choices[0].message.content.strip()
        structured = self._convert_to_pydantic_model(content, output_schema)
        return LlmResponse(
            response=structured,
            raw_response=content,
            model=model,
            total_tokens=response.usage.total_tokens if response.usage else 0,
            prompt_tokens=response.usage.prompt_tokens if response.usage else 0,
            completion_tokens=response.usage.completion_tokens if response.usage else 0,
        )
