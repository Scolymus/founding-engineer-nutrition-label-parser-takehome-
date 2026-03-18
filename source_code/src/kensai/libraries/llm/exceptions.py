class LlmException(Exception):
    """Base class for all LLM exceptions."""


class LlmModelNotSupportedError(LlmException):
    """Raised when a model is not supported by the provider."""


class LlmProviderNotInitializedError(LlmException):
    """Raised when the required provider has not been initialized."""


class LlmBaseModelValidationError(LlmException):
    """Raised when structured output parsing fails."""


class LlmEmptyResponseError(LlmException):
    """Raised when the provider returns an empty response."""


class LlmMaxTokensError(LlmException):
    """Raised when max tokens are reached on a structured output call."""
