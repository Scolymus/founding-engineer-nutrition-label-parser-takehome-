"""LLM-based extraction layer.

Receives pre-processed text from Docling, selects the appropriate prompt,
and calls the configured LLM provider to obtain a structured ExtractionResult.
"""

from kensai.core import logger
from kensai.libraries.llm import LlmChatMessage, LlmMessageRole, LlmModel, LlmRequestOptions
from kensai.libraries.llm.base import BaseProvider
from kensai.schemas.extraction import ContentType, ExtractionResult

from .prompts import PROMPT_MIXED, PROMPT_PARAGRAPH, PROMPT_TABLE

_PROMPT_MAP = {
    ContentType.TABLE: PROMPT_TABLE,
    ContentType.PARAGRAPH: PROMPT_PARAGRAPH,
    ContentType.MIXED: PROMPT_MIXED,
}


class LlmExtractor:
    def __init__(self, provider: BaseProvider, model: LlmModel) -> None:
        self._provider = provider
        self._model = model

    async def extract(
        self, text: str, content_type: ContentType, options: LlmRequestOptions | None = None
    ) -> ExtractionResult:
        logger.info(f"Calling LLM for extraction (content_type={content_type.value})")
        response = await self._provider.create(
            messages=self._build_messages(content_type, text),
            model=self._model,
            options=options or LlmRequestOptions(temperature=0),
            output_schema=ExtractionResult,
        )

        if isinstance(response.response, ExtractionResult):
            return response.response

        # Fallback: try to parse raw_response as JSON.
        # Ideally create() always returns a valid ExtractionResult or raises.
        return ExtractionResult.model_validate_json(response.raw_response)

    def _build_messages(self, content_type: ContentType, text: str) -> list[LlmChatMessage]:
        prompt = _PROMPT_MAP[content_type].format(text=text)
        return [LlmChatMessage(role=LlmMessageRole.USER, content=prompt)]
