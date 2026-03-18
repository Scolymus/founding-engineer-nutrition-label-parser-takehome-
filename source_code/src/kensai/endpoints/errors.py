"""Standardized error handling for API endpoints.

Provides a consistent error format across all endpoints, hiding internal
details from the client while logging the full context.
"""

import functools
import traceback
from collections.abc import Callable
from typing import Any

from fastapi import HTTPException, status

from kensai.core import logger


def standard_error_responses() -> dict[int | str, dict[str, Any]]:
    """Return standardized error response definitions, reusable across all endpoints."""
    return {
        415: {"description": "Unsupported media type"},
        500: {
            "description": "Internal server error",
            "content": {
                "application/json": {
                    "example": {
                        "error": "upstream_error",
                        "message": "An error occurred processing your request",
                        "service": "endpoint",
                    }
                }
            },
        },
    }


def _error_is_documented(e: Exception) -> bool:
    if isinstance(e, HTTPException):
        if e.status_code in standard_error_responses():
            return True
    return False

def handle_endpoint_errors(service_name: str, error_message: str) -> Callable:
    """Decorator for standardized endpoint error handling.

    Always logs the error first. If the exception is an HTTPException with a
    documented status code, re-raises it using the standard_error_responses detail.
    Otherwise raises a 500 with the standard error shape.
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                logger.error(f"Error in {service_name}: {e!s}")
                logger.error(f"Full traceback:\n{traceback.format_exc()}")
                if _error_is_documented(e):
                    raise HTTPException(
                        status_code=e.status_code,
                        detail=standard_error_responses()[e.status_code],
                    )
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail={
                        "error": "upstream_error",
                        "message": error_message,
                        "service": service_name,
                    },
                )

        return wrapper

    return decorator
