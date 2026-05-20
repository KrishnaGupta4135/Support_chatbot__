"""Live-agent queue backed by Redis. Falls back to a local in-memory list."""

from __future__ import annotations

import threading
from collections import deque
from typing import Deque, Optional

from app.config import get_settings
from app.logger import get_logger

logger = get_logger("services.agent_queue")

_QUEUE_KEY = "agent_queue:pending"
_lock = threading.Lock()
_local_queue: Deque[str] = deque()
_redis_client = None  # cached


def _get_redis():
    global _redis_client
    if _redis_client is not None:
        return _redis_client
    try:
        import redis  # local import; redis is in requirements.txt

        client = redis.Redis.from_url(
            get_settings().redis_url, decode_responses=True, socket_connect_timeout=2
        )
        client.ping()
        _redis_client = client
        return client
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis unavailable, using in-memory agent queue: %s", exc)
        return None


def enqueue(session_id: str) -> int:
    r = _get_redis()
    if r is not None:
        return int(r.rpush(_QUEUE_KEY, session_id))
    with _lock:
        if session_id not in _local_queue:
            _local_queue.append(session_id)
        return len(_local_queue)


def list_pending(limit: int = 50) -> list[str]:
    r = _get_redis()
    if r is not None:
        return r.lrange(_QUEUE_KEY, 0, limit - 1)
    with _lock:
        return list(_local_queue)[:limit]


def claim_next() -> Optional[str]:
    r = _get_redis()
    if r is not None:
        return r.lpop(_QUEUE_KEY)
    with _lock:
        return _local_queue.popleft() if _local_queue else None


def remove(session_id: str) -> bool:
    r = _get_redis()
    if r is not None:
        return bool(r.lrem(_QUEUE_KEY, 0, session_id))
    with _lock:
        try:
            _local_queue.remove(session_id)
            return True
        except ValueError:
            return False
