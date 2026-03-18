from enum import Enum


class LlmProvider(Enum):
    """Supported LLM providers."""

    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    QWEN = "qwen"


class LlmModel(Enum):
    """Base enum for all LLM models."""


class LlmModelOpenAI(LlmModel):
    """OpenAI GPT-5 family."""

    GPT5 = "gpt-5"
    GPT5_MINI = "gpt-5-mini"
    GPT5_NANO = "gpt-5-nano"


class LlmModelAnthropic(LlmModel):
    """Anthropic Claude 4 family."""

    OPUS_4_6 = "claude-opus-4-6"
    SONNET_4_6 = "claude-sonnet-4-6"
    HAIKU_4_5 = "claude-haiku-4-5-20251001"


class LlmModelQwen(LlmModel):
    """Qwen local models (via Ollama)."""

    QWEN_2_5_VL_7B = "qwen2.5vl:7b"
    QWEN_2_5_VL_3B = "qwen2.5vl:3b"


ALL_LLM_MODELS = [LlmModelOpenAI, LlmModelAnthropic, LlmModelQwen]


class LlmMessageRole(Enum):
    """Chat message roles."""

    ROLE = "role"
    CONTENT = "content"
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
