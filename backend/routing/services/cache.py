import threading
import time
from typing import Any, Optional


class TTLCache:
    """Thread-safe in-memory TTL cache for external API responses."""

    def __init__(self, max_size: int = 1024):
        self._store: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()
        self._max_size = max_size

    def get(self, key: str) -> Optional[Any]:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if now >= expires_at:
                del self._store[key]
                return None
            return value

    def set(self, key: str, value: Any, ttl_seconds: int = 600) -> None:
        expires_at = time.monotonic() + ttl_seconds
        with self._lock:
            if len(self._store) >= self._max_size:
                self._evict_expired_or_oldest()
            self._store[key] = (expires_at, value)

    def _evict_expired_or_oldest(self) -> None:
        now = time.monotonic()
        expired = [k for k, (exp, _) in self._store.items() if now >= exp]
        for k in expired:
            del self._store[k]
        if len(self._store) >= self._max_size:
            oldest_key = min(self._store.items(), key=lambda item: item[1][0])[0]
            del self._store[oldest_key]

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


api_cache = TTLCache(max_size=2048)
