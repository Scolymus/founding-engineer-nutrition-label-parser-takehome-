"""OpenAI provider."""

from typing import Any, ClassVar

from openai import NOT_GIVEN, AsyncOpenAI
from openai.types.chat import ParsedChatCompletion
from pydantic import BaseModel

from kensai.core import logger
from ..base import BaseProvider
from ..exceptions import LlmEmptyResponseError
from ....schemas import (
    LlmChatMessage,
    LlmModel,
    LlmModelOpenAI,
    LlmRequestOptions,
    LlmResponse,
)
from ..utils import check_model


class OpenAIProvider(BaseProvider):
    """Provider for OpenAI and OpenAI-compatible APIs."""

    LLM_MODEL_CLASS: ClassVar[type[LlmModel]] = LlmModelOpenAI

    def _init_client(self) -> None:
        if not self.api_key:
            raise ValueError("OpenAI API key not available")
        self.async_client = AsyncOpenAI(api_key=self.api_key)

    @check_model()
    async def create(
        self,
        messages: list[LlmChatMessage],
        model: LlmModel,
        options: LlmRequestOptions,
        output_schema: type[BaseModel] | None = None,
    ) -> LlmResponse:
        api_messages, api_params = self._prepare_client_params(messages, model, options)
        response_format = output_schema if output_schema else NOT_GIVEN
        response = await self.async_client.chat.completions.parse(
            model=model.value,
            messages=api_messages,
            response_format=response_format,
            **api_params,
        )
        return self._format_response(response, model, options, output_schema)

    # TODO: streaming — async def stream(...) -> AsyncGenerator[str, None]
    # TODO: sync variants — create_sync, stream_sync

    def _prepare_client_params(
        self,
        messages: list[LlmChatMessage],
        model: LlmModel,
        options: LlmRequestOptions,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        logger.info(f"Calling {self.__class__.__name__} with model: {model.value}")
        return self._format_messages(messages), self._prepare_options(options)

    def _prepare_options(self, options: LlmRequestOptions) -> dict[str, Any]:
        options = self._merge_options(options)
        params: dict[str, Any] = {}
        if options.temperature is not None:
            params["temperature"] = options.temperature
        if options.top_p is not None:
            params["top_p"] = options.top_p
        if options.max_tokens is not None:
            params["max_tokens"] = options.max_tokens
        if options.seed is not None:
            params["seed"] = options.seed
        if options.stop_sequences:
            params["stop"] = options.stop_sequences
        return params

    def _format_response(
        self,
        response: ParsedChatCompletion,
        model: LlmModel,
        options: LlmRequestOptions,
        output_schema: type[BaseModel] | None = None,
    ) -> LlmResponse:
        if (
            not response.choices
            or not response.choices[0].message
            or not response.choices[0].message.content
        ):
            raise LlmEmptyResponseError("No content returned from OpenAI")
        content = response.choices[0].message.content.strip()
        if response.choices[0].message.parsed:
            structured: BaseModel | str = response.choices[0].message.parsed
        else:
            structured = self._convert_to_pydantic_model(content, output_schema)
        return LlmResponse(
            response=structured,
            raw_response=content,
            model=model,
            total_tokens=response.usage.total_tokens if response.usage else 0,
            prompt_tokens=response.usage.prompt_tokens if response.usage else 0,
            completion_tokens=response.usage.completion_tokens if response.usage else 0,
        )

