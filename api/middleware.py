"""
Custom Middleware

1. RequestTimingMiddleware — adds X-Process-Time header to every response
2. GlobalExceptionHandler    — catches unhandled exceptions, returns JSON 500
"""

import logging
import time
import traceback

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


class RequestTimingMiddleware(BaseHTTPMiddleware):
    """
    Adds X-Process-Time (seconds) header to every response.
    Also logs method + path + status + duration at INFO level.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = round(time.perf_counter() - start, 4)

        response.headers["X-Process-Time"] = str(elapsed)
        logger.info(
            f"{request.method} {request.url.path} "
            f"→ {response.status_code} ({elapsed}s)"
        )
        return response


async def http_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Global fallback for unhandled 500 errors.
    Returns a clean JSON body instead of an HTML traceback.
    """
    logger.error(
        f"Unhandled exception on {request.method} {request.url.path}: {exc}\n"
        + traceback.format_exc()
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_server_error",
            "detail": "An unexpected error occurred. Check server logs.",
        },
    )
