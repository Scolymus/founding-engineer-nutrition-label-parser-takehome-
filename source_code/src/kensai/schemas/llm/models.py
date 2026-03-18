from typing import Any

from pydantic import BaseModel

from .enums import LlmMessageRole, LlmModel


class LlmRequestOptions(BaseModel):
    """Options for an LLM API request."""

    temperature: float | None = None
    top_p: float | None = None
    max_tokens: int | None = None
    stop_sequences: list[str] | None = None
    seed: int | None = None


class LlmChatMessage(BaseModel):
    """A single message in a chat conversation."""

    role: LlmMessageRole
    content: str

    def to_dict(self) -> dict[str, Any]:
        return {"role": self.role.value, "content": self.content.strip()}


class LlmResponse(BaseModel):
    """Standardised response from any LLM provider."""

    response: BaseModel | str
    raw_response: Any | None = None
    model: LlmModel
    total_tokens: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0

    def content_as_str(self) -> str:
        if isinstance(self.response, BaseModel):
            return self.response.model_dump_json()
        return self.response
