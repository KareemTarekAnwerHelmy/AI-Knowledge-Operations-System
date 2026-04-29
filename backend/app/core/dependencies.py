import logging
from fastapi import Request
from .logging import LOGGER, get_request_id


def get_logger(request: Request) -> logging.LoggerAdapter:
    """FastAPI dependency that provides a request-scoped logger with request ID."""
    request_id = request.headers.get("X-Request-ID", get_request_id())
    return logging.LoggerAdapter(LOGGER, {"request_id": request_id})

def rate_limit(request: Request):
    """Dependency to apply rate limiting based on client IP."""
    from app.core.redis import RateLimiter
    from fastapi import HTTPException, status
    
    # Simple limit: 20 requests per minute
    ip = request.client.host if request.client else "unknown"
    if RateLimiter.is_rate_limited(ip, limit=20, window=60):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please try again later."
        )
