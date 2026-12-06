"""Concurrency-bounded DAG scheduler with global/workspace limits and Redis coordination."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID

import redis.asyncio as aioredis


@dataclass(frozen=True, slots=True)
class ScheduledTaskSlot[T]:
    """Result wrapper preserving task_key alongside execution outcome."""

    task_key: str
    result: T


class ExecutionScheduler:
    """Runs independent ready DAG tasks concurrently within workspace and global bounds."""

    def __init__(
        self,
        *,
        max_workspace_concurrency: int = 4,
        max_global_concurrency: int = 20,
        redis_client: aioredis.Redis | None = None,
    ) -> None:
        self.max_workspace_concurrency = max(1, max_workspace_concurrency)
        self.max_global_concurrency = max(1, max_global_concurrency)
        self.redis_client = redis_client
        self._global_semaphore = asyncio.Semaphore(self.max_global_concurrency)

    async def _acquire_redis_counter(self, workspace_id: UUID, limit: int) -> str | None:
        if self.redis_client is None:
            return None
        key = f"finpilot:orchestrator:ws:{workspace_id}:active_tasks"
        try:
            count = await self.redis_client.incr(key)
            await self.redis_client.expire(key, 300)
            if count > limit:
                await self.redis_client.decr(key)
                return None
            return key
        except Exception:  # noqa: BLE001
            # Degrade gracefully to local asyncio semaphore when Redis is unavailable.
            return None

    async def _release_redis_counter(self, key: str | None) -> None:
        if key is None or self.redis_client is None:
            return
        try:
            val = await self.redis_client.decr(key)
            if val <= 0:
                await self.redis_client.delete(key)
        except Exception:  # noqa: BLE001
            return

    async def run_batch[T](
        self,
        *,
        workspace_id: UUID,
        task_keys: list[str],
        concurrency_limit: int | None,
        worker_fn: Callable[[str], Awaitable[T]],
    ) -> list[ScheduledTaskSlot[T]]:
        """Execute ready tasks concurrently up to effective workspace/global limits."""
        effective_limit = min(
            self.max_workspace_concurrency,
            max(1, concurrency_limit or self.max_workspace_concurrency),
            self.max_global_concurrency,
        )
        ws_semaphore = asyncio.Semaphore(effective_limit)

        async def _run_one(key: str) -> ScheduledTaskSlot[T]:
            async with self._global_semaphore, ws_semaphore:
                redis_key: str | None = None
                if self.redis_client is not None:
                    # Try acquiring distributed workspace slot briefly without starving.
                    for _ in range(5):
                        redis_key = await self._acquire_redis_counter(workspace_id, effective_limit)
                        if redis_key is not None:
                            break
                        await asyncio.sleep(0.02)
                try:
                    outcome = await worker_fn(key)
                    return ScheduledTaskSlot(task_key=key, result=outcome)
                finally:
                    await self._release_redis_counter(redis_key)

        tasks = [asyncio.create_task(_run_one(k)) for k in task_keys]
        results: list[ScheduledTaskSlot[T]] = []
        raw_results = await asyncio.gather(*tasks, return_exceptions=False)
        results.extend(raw_results)
        return results

    def compute_fair_priority_order(
        self,
        task_keys: list[str],
        *,
        priorities: dict[str, int],
        attempts: dict[str, int],
    ) -> list[str]:
        """Sort ready tasks to prevent starvation of older/higher-priority work."""
        return sorted(
            task_keys,
            key=lambda k: (priorities.get(k, 100), attempts.get(k, 0), k),
        )
