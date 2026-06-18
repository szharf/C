# BankAgent Engine Cache Module (Redis)

import redis.asyncio as aioredis
from typing import Optional, Any
import json
from app.config import settings


class RedisCache:
    """Async Redis cache manager"""

    def __init__(self):
        self.redis: Optional[aioredis.Redis] = None

    async def connect(self) -> None:
        """Connect to Redis"""
        self.redis = await aioredis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
        )

    async def disconnect(self) -> None:
        """Close Redis connection"""
        if self.redis:
            await self.redis.close()

    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        if not self.redis:
            return None
        value = await self.redis.get(key)
        if value:
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return value
        return None

    async def set(
        self,
        key: str,
        value: Any,
        expire: int = 3600,
    ) -> None:
        """Set value in cache with expiration"""
        if not self.redis:
            return
        if isinstance(value, (dict, list)):
            value = json.dumps(value)
        await self.redis.set(key, value, ex=expire)

    async def delete(self, key: str) -> None:
        """Delete key from cache"""
        if not self.redis:
            return
        await self.redis.delete(key)

    async def exists(self, key: str) -> bool:
        """Check if key exists"""
        if not self.redis:
            return False
        return bool(await self.redis.exists(key))

    async def keys(self, pattern: str = "*") -> list:
        """Get all keys matching pattern"""
        if not self.redis:
            return []
        return await self.redis.keys(pattern)


# Global cache instance
cache = RedisCache()
