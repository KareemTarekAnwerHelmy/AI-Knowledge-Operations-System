import json
import logging
from typing import Optional, Any
from redis import Redis

from app.core.settings import settings

logger = logging.getLogger("aiops")

redis_client = Redis.from_url(settings.REDIS_URL, decode_responses=True)


class CacheService:
    """Simple Redis-based caching layer for API responses."""
    
    @staticmethod
    def get(key: str) -> Optional[Any]:
        try:
            val = redis_client.get(key)
            if val:
                return json.loads(val)
        except Exception as e:
            logger.warning(f"Cache get failed: {e}")
        return None

    @staticmethod
    def set(key: str, value: Any, ttl: int = 300) -> None:
        try:
            redis_client.setex(key, ttl, json.dumps(value))
        except Exception as e:
            logger.warning(f"Cache set failed: {e}")


class RateLimiter:
    """Token bucket rate limiter using Redis."""
    
    @staticmethod
    def is_rate_limited(ip: str, limit: int = 10, window: int = 60) -> bool:
        """Return True if rate limit is exceeded."""
        key = f"rate_limit:{ip}"
        try:
            current = redis_client.get(key)
            if current and int(current) >= limit:
                return True
            
            pipe = redis_client.pipeline()
            pipe.incr(key)
            if current is None:
                pipe.expire(key, window)
            pipe.execute()
            return False
        except Exception as e:
            logger.warning(f"Rate limiter failed: {e}")
            return False # Fail open
