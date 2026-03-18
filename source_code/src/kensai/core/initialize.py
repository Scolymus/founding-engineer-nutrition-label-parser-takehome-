"""Service initialization.

Called during FastAPI startup (lifespan) to ensure all services
are created inside the same event loop as FastAPI.
"""

from kensai.libraries.llm import LlmProviders, LlmRequestOptions
from kensai.services.extractor.service import LabelExtractor

from .config import settings

_extractor: LabelExtractor | None = None


def initialize_services() -> None:
    """Create all service singletons.

    Must be called inside the FastAPI lifespan so that any async resources
    live in the correct event loop.
    """
    global _extractor

    LlmProviders.initialize(
        anthropic_api_key=settings.anthropic_api_key,
        openai_api_key=settings.openai_api_key,
        qwen_base_url=settings.qwen_base_url,
        config=LlmRequestOptions(
            temperature=settings.default_temperature,
            max_tokens=settings.default_max_tokens,
        ),
    )

    _extractor = LabelExtractor(output_dir=settings.output_dir)


def get_extractor() -> LabelExtractor:
    """FastAPI dependency that returns the extractor singleton."""
    return _extractor  # type: ignore[return-value]
