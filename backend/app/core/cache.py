"""Redis caching service with transparent in-memory TTL fallback."""

import hashlib
import json
import logging
import time
from typing import Any, Dict, Optional, Tuple
from app.core.config import get_settings

logger = logging.getLogger("pharmarag.cache")


class CacheService:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._redis = None
        self._memory_store: Dict[str, Tuple[float, str]] = {}
        self.hits: int = 0
        self.misses: int = 0
        self._connect_redis()

    def _connect_redis(self) -> None:
        if not self._settings.REDIS_URL or self._settings.REDIS_URL.lower() == "memory":
            self._redis = None
            return
        try:
            import redis

            client = redis.Redis.from_url(
                self._settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=1.2,
                socket_timeout=1.2,
            )
            client.ping()
            self._redis = client
            logger.info("Connected to Redis cache at %s", self._settings.REDIS_URL)
        except Exception as exc:
            self._redis = None
            logger.info("Redis unavailable (%s); using in-memory TTL cache fallback.", exc)

    @staticmethod
    def build_key(namespace: str, payload: Any) -> str:
        serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
        digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:24]
        return f"pharmarag:{namespace}:{digest}"

    def get(self, key: str) -> Optional[Any]:
        if self._redis is not None:
            try:
                raw = self._redis.get(key)
                if raw is not None:
                    self.hits += 1
                    return json.loads(raw)
                self.misses += 1
                return None
            except Exception:
                pass

        entry = self._memory_store.get(key)
        if entry is not None:
            expires_at, raw = entry
            if time.time() < expires_at:
                self.hits += 1
                return json.loads(raw)
            self._memory_store.pop(key, None)

        self.misses += 1
        return None

    def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        ttl = ttl_seconds or self._settings.CACHE_TTL_SECONDS
        raw = json.dumps(value, ensure_ascii=False, default=str)
        if self._redis is not None:
            try:
                self._redis.setex(key, ttl, raw)
                return
            except Exception:
                pass

        if len(self._memory_store) > 1000:
            now = time.time()
            expired = [k for k, (exp, _) in self._memory_store.items() if exp <= now]
            for k in expired:
                self._memory_store.pop(k, None)
        self._memory_store[key] = (time.time() + ttl, raw)

    def invalidate_prefix(self, prefix: str = "pharmarag:") -> None:
        if self._redis is not None:
            try:
                for key in self._redis.scan_iter(f"{prefix}*"):
                    self._redis.delete(key)
            except Exception:
                pass
        keys_to_remove = [k for k in self._memory_store if k.startswith(prefix)]
        for k in keys_to_remove:
            self._memory_store.pop(k, None)

    @property
    def hit_rate(self) -> float:
        total = self.hits + self.misses
        return round((self.hits / total) * 100.0, 2) if total > 0 else 0.0

    @property
    def backend_type(self) -> str:
        return "redis" if self._redis is not None else "memory_ttl"


cache_service = CacheService()
