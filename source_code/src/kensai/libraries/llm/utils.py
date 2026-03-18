"""Utility functions for LLM providers."""

import asyncio
import functools
from collections.abc import Callable
from typing import Any

from .exceptions import LlmModelNotSupportedError
from ...schemas import LlmModel


def _get_model_name(args: tuple, kwargs: dict) -> str | None:
    if "model" in kwargs:
        return kwargs["model"].value
    for arg in args:
        if isinstance(arg, LlmModel):
            return arg.value
    return None


def _get_model_class(model: LlmModel | None, args: tuple) -> type[LlmModel]:
    if model is None:
        return args[0].LLM_MODEL_CLASS  # type: ignore[attr-defined]
    return type(model)


def check_model(model: LlmModel | None = None) -> Callable:
    """Decorator that validates the model is supported by the provider."""

    def decorator(func: Callable) -> Callable:
        if asyncio.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                model_name = _get_model_name(args, kwargs)
                model_class = _get_model_class(model, args)
                try:
                    model_class(model_name)
                except ValueError as e:
                    raise LlmModelNotSupportedError(
                        f"Model {model_name} is not supported by {model_class}"
                    ) from e
                return await func(*args, **kwargs)

            return async_wrapper

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            model_name = _get_model_name(args, kwargs)
            model_class = _get_model_class(model, args)
            try:
                model_class(model_name)
            except ValueError as e:
                raise LlmModelNotSupportedError(
                    f"Model {model_name} is not supported by {model_class}"
                ) from e
            return func(*args, **kwargs)

        return sync_wrapper

    return decorator
