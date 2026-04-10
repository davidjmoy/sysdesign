"""Simple LRU in-memory cache for hot short-codes."""

from collections import OrderedDict
import threading


class LRUCache:
    def __init__(self, capacity: int = 1024):
        self._capacity = capacity
        self._store: OrderedDict[str, str] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: str) -> str | None:
        with self._lock:
            if key not in self._store:
                return None
            self._store.move_to_end(key)
            return self._store[key]

    def put(self, key: str, value: str):
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = value
            if len(self._store) > self._capacity:
                self._store.popitem(last=False)

    def invalidate(self, key: str):
        with self._lock:
            self._store.pop(key, None)

    def size(self) -> int:
        return len(self._store)


# Global cache instance
url_cache = LRUCache(capacity=2048)
