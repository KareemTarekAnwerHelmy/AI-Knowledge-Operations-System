import logging
import sys
import uuid
from typing import Callable
from fastapi import Request

# Basic JSON logger
LOGGER = logging.getLogger("aiops")
LOGGER.setLevel(logging.INFO)
handler = logging.StreamHandler(sys.stdout)
formatter = logging.Formatter(
    '{"timestamp":"%(asctime)s","level":"%(levelname)s","request_id":"%(request_id)s","module":"%(name)s","msg":"%(message)s"}'
)
handler.setFormatter(formatter)
LOGGER.addHandler(handler)

def get_request_id() -> str:
    """Generate a UUID4 request identifier."""
    return str(uuid.uuid4())

def request_logger(request: Request) -> Callable:
    """Dependency that injects a logger bound to the current request ID."""
    request_id = request.headers.get("X-Request-ID", get_request_id())
    extra = {"request_id": request_id}
    request_logger = logging.LoggerAdapter(LOGGER, extra)
    return request_logger
