"""Redis cache with a transparent in-memory fallback."""
import json
import os
import threading
import time

class CacheStore:
    def __init__(self):
        self._memory = {}
        self._lock = threading.Lock()
        self._redis = None
        url = os.getenv('REDIS_URL', '').strip()
        if url:
            try:
                import redis
                client = redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1, decode_responses=True)
                client.ping()
                self._redis = client
            except Exception:
                self._redis = None

    @property
    def backend(self):
        return 'redis' if self._redis else 'memory'

    def get(self, key):
        try:
            if self._redis:
                value = self._redis.get(key)
                return json.loads(value) if value else None
        except Exception:
            self._redis = None
        with self._lock:
            item = self._memory.get(key)
            if not item or item[0] < time.time():
                self._memory.pop(key, None)
                return None
            return item[1]

    def set(self, key, value, ttl):
        try:
            if self._redis:
                self._redis.setex(key, ttl, json.dumps(value))
                return
        except Exception:
            self._redis = None
        with self._lock:
            self._memory[key] = (time.time() + ttl, value)

cache = CacheStore()
