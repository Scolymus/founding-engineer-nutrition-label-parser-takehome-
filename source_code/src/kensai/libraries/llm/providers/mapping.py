from ..base import BaseProvider
from ....schemas import LlmProvider
from .anthropic import AnthropicProvider
from .openai import OpenAIProvider
from .qwen import QwenProvider

providerMap: dict[LlmProvider, type[BaseProvider]] = {
    LlmProvider.OPENAI: OpenAIProvider,
    LlmProvider.ANTHROPIC: AnthropicProvider,
    LlmProvider.QWEN: QwenProvider,
}
