"""Policy-aware workspace-isolated Redis cache for read-only MCP tool executions."""

import hashlib
import json
import logging
from typing import Any
from uuid import UUID

from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)


def compute_arguments_hash(arguments: dict[str, Any]) -> str:
    """Produce a deterministic SHA-256 digest of normalized JSON arguments."""
    canonical = json.dumps(arguments, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_cache_key(
    *,
    workspace_id: UUID,
    provider_code: str,
    tool_id: UUID,
    arguments: dict[str, Any],
) -> str:
    """Construct a tenant-isolated Redis key for MCP response caching."""
    args_hash = compute_arguments_hash(arguments)
    return f"finpilot:mcp:cache:{workspace_id}:{provider_code.upper()}:{tool_id}:{args_hash}"


class MCPCacheManager:
    """Workspace-isolated cache manager that degrades safely when Redis is unavailable."""

    def __init__(self, redis_client: Redis | None) -> None:
        self._redis = redis_client

    async def get_cached(self, key: str) -> dict[str, Any] | None:
        """Fetch a cached JSON payload or return None on miss/Redis failure."""
        if self._redis is None:
            return None
        try:
            raw = await self._redis.get(key)
            if not raw:
                return None
            decoded = json.loads(raw)
            return decoded if isinstance(decoded, dict) else None
        except (RedisError, json.JSONDecodeError, TypeError) as exc:
            logger.warning(
                "MCP cache read failed; continuing without cache", extra={"error": str(exc)}
            )
            return None

    async def set_cached(self, key: str, payload: dict[str, Any], *, ttl_seconds: int) -> None:
        """Store a cached JSON payload with bounded TTL; swallow Redis outages cleanly."""
        if self._redis is None or ttl_seconds <= 0:
            return
        try:
            serialized = json.dumps(payload, separators=(",", ":"), default=str)
            await self._redis.set(key, serialized, ex=ttl_seconds)
        except (RedisError, TypeError) as exc:
            logger.warning("MCP cache write failed; continuing", extra={"error": str(exc)})

    async def invalidate_pattern(self, pattern: str) -> int:
        """Invalidate matching MCP cache keys when server/tool policies change."""
        if self._redis is None:
            return 0
        deleted = 0
        try:
            keys: list[str] = []
            async for key in self._redis.scan_iter(match=pattern, count=100):
                keys.append(key)
            if keys:
                deleted = int(await self._redis.delete(*keys))
        except RedisError as exc:
            logger.warning("MCP cache invalidation failed", extra={"error": str(exc)})
        return deleted
