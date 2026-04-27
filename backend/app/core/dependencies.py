import logging
from fastapi import Request
from .logging import LOGGER, get_request_id


def get_logger(request: Request) -> logging.LoggerAdapter:
    """FastAPI dependency that provides a request-scoped logger with request ID."""
    request_id = request.headers.get("X-Request-ID", get_request_id())
    return logging.LoggerAdapter(LOGGER, {"request_id": request_id})
