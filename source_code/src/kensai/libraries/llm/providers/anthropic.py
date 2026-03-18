"""Anthropic provider."""

import json
from typing import Any, ClassVar

from anthropic import AsyncAnthropic
from anthropic.types import Message
from pydantic import BaseModel

from kensai.core import logger
from ..base import BaseProvider
from ..exceptions import LlmEmptyResponseError
from ....schemas import (
    LlmChatMessage,
    LlmMessageRole,
    LlmModel,
    LlmModelAnthropic,
    LlmRequestOptions,
    LlmResponse,
)
from ..utils import check_model


class AnthropicProvider(BaseProvider):
    """Provider for Anthropic Claude models."""

    LLM_MODEL_CLASS: ClassVar[type[LlmModel]] = LlmModelAnthropic

    def _init_client(self) -> None:
        if not self.api_key:
            raise ValueError("Anthropic API key not available")
        self.async_client = AsyncAnthropic(api_key=self.api_key)

    @check_model()
    async def create(
        self,
        messages: list[LlmChatMessage],
        model: LlmModel,
        options: LlmRequestOptions,
        output_schema: type[BaseModel] | None = None,
    ) -> LlmResponse:
        other_content, system_content, api_params = self._prepare_client_params(
            messages, model, options, output_schema
        )
        response = await self.async_client.messages.create(
            model=model.value,
            messages=other_content,
            system=system_content or "",
            **api_params,
        )
        return self._format_response(response, model, options, output_schema)

    # TODO: streaming — async def stream(...) -> AsyncGenerator[str, None]
    # TODO: sync variants — create_sync, stream_sync

    def _prepare_client_params(
        self,
        messages: list[LlmChatMessage],
        model: LlmModel,
        options: LlmRequestOptions | None = None,
        output_schema: type[BaseModel] | None = None,
    ) -> tuple[list[dict[str, Any]], str | None, dict[str, Any]]:
        api_params = self._prepare_options(model, options)
        other_content, system_content = self._extract_system_content(messages)
        system_content = self._add_output_schema(output_schema, system_content)
        logger.info(f"Calling Anthropic with model: {model.value}")
        return other_content, system_content, api_params

    def _prepare_options(
        self, model: LlmModel, options: LlmRequestOptions | None = None
    ) -> dict[str, Any]:
        options = self._merge_options(options)
        params: dict[str, Any] = {}
        if options.temperature is not None:
            params["temperature"] = options.temperature
        if options.top_p is not None:
            params["top_p"] = options.top_p
        params["max_tokens"] = options.max_tokens or 8096
        if options.stop_sequences:
            params["stop_sequences"] = options.stop_sequences
        return params

    def _extract_system_content(
        self, messages: list[LlmChatMessage]
    ) -> tuple[list[dict[str, Any]], str | None]:
        system_msgs = [m for m in messages if m.role == LlmMessageRole.SYSTEM]
        other_msgs = [m for m in messages if m.role != LlmMessageRole.SYSTEM]
        system_content = "\n\n".join(m.content.strip() for m in system_msgs) or None
        other_content = [{"role": m.role.value, "content": m.content} for m in other_msgs]
        return other_content, system_content

    def _add_output_schema(
        self, output_schema: type[BaseModel] | None, system_content: str | None
    ) -> str | None:
        if not output_schema:
            return system_content
        schema_json = json.dumps(output_schema.model_json_schema())
        instructions = (
            "\n\nRespond with a valid JSON object matching this schema. "
            f"Schema: {schema_json}\n"
            "Output ONLY the JSON object — no explanations, no markdown."
        )
        return (system_content + instructions) if system_content else instructions.lstrip()

    def _format_response(
        self,
        response: Message,
        model: LlmModel,
        options: LlmRequestOptions,
        output_schema: type[BaseModel] | None = None,
    ) -> LlmResponse:
        if not response.content or not response.content[0].text.strip():
            raise LlmEmptyResponseError("No content returned from Anthropic")
        content = response.content[0].text.strip()
        structured = self._convert_to_pydantic_model(content, output_schema)
        return LlmResponse(
            response=structured,
            raw_response=content,
            model=model,
            total_tokens=response.usage.input_tokens + response.usage.output_tokens,
            prompt_tokens=response.usage.input_tokens,
            completion_tokens=response.usage.output_tokens,
        )

