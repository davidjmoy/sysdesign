"""Caching demonstration — multiple eviction policies side by side.

Simulates a slow database and shows how different cache strategies
affect hit rate, latency, and memory usage.
"""

import time
import random
import threading
from collections import OrderedDict


class SlowDatabase:
    """Simulates a slow backend database with ~200ms latency."""

    def __init__(self):
        self._data: dict[str, str] = {}
        self._query_count = 0
        self._lock = threading.Lock()
        # Pre-populate with sample data
        for i in range(1000):
            self._data[f"key:{i}"] = f"value-{i}-{'x' * random.randint(10, 100)}"

    def get(self, key: str) -> str | None:
        with self._lock:
            self._query_count += 1
        time.sleep(0.05)  # simulate slow query (50ms)
        return self._data.get(key)

    def set(self, key: str, value: str):
        self._data[key] = value

    @property
    def query_count(self) -> int:
        return self._query_count

    def reset_count(self):
        with self._lock:
            self._query_count = 0


class LRUCache:
    """Least Recently Used — evicts the item not accessed for the longest time."""

    def __init__(self, capacity: int):
        self.capacity = capacity
        self._store: OrderedDict[str, str] = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> str | None:
        if key in self._store:
            self._store.move_to_end(key)
            self.hits += 1
            return self._store[key]
        self.misses += 1
        return None

    def put(self, key: str, value: str):
        if key in self._store:
            self._store.move_to_end(key)
        self._store[key] = value
        if len(self._store) > self.capacity:
            self._store.popitem(last=False)

    def clear(self):
        self._store.clear()
        self.hits = 0
        self.misses = 0

    @property
    def size(self) -> int:
        return len(self._store)

    def items_preview(self, n: int = 10) -> list[str]:
        return list(self._store.keys())[-n:]


class LFUCache:
    """Least Frequently Used — evicts the item with the fewest accesses."""

    def __init__(self, capacity: int):
        self.capacity = capacity
        self._store: dict[str, str] = {}
        self._freq: dict[str, int] = {}
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> str | None:
        if key in self._store:
            self._freq[key] += 1
            self.hits += 1
            return self._store[key]
        self.misses += 1
        return None

    def put(self, key: str, value: str):
        if key in self._store:
            self._freq[key] += 1
            self._store[key] = value
            return
        if len(self._store) >= self.capacity:
            # Evict least frequently used
            min_freq = min(self._freq.values())
            for k in list(self._freq):
                if self._freq[k] == min_freq:
                    del self._store[k]
                    del self._freq[k]
                    break
        self._store[key] = value
        self._freq[key] = 1

    def clear(self):
        self._store.clear()
        self._freq.clear()
        self.hits = 0
        self.misses = 0

    @property
    def size(self) -> int:
        return len(self._store)

    def items_preview(self, n: int = 10) -> list[dict]:
        sorted_items = sorted(self._freq.items(), key=lambda x: x[1], reverse=True)
        return [{"key": k, "freq": f} for k, f in sorted_items[:n]]


class FIFOCache:
    """First In First Out — evicts the oldest inserted item."""

    def __init__(self, capacity: int):
        self.capacity = capacity
        self._store: OrderedDict[str, str] = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> str | None:
        if key in self._store:
            self.hits += 1
            return self._store[key]
        self.misses += 1
        return None

    def put(self, key: str, value: str):
        if key not in self._store and len(self._store) >= self.capacity:
            self._store.popitem(last=False)
        self._store[key] = value

    def clear(self):
        self._store.clear()
        self.hits = 0
        self.misses = 0

    @property
    def size(self) -> int:
        return len(self._store)


class RandomCache:
    """Random Replacement — evicts a random item."""

    def __init__(self, capacity: int):
        self.capacity = capacity
        self._store: dict[str, str] = {}
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> str | None:
        if key in self._store:
            self.hits += 1
            return self._store[key]
        self.misses += 1
        return None

    def put(self, key: str, value: str):
        if key not in self._store and len(self._store) >= self.capacity:
            evict_key = random.choice(list(self._store.keys()))
            del self._store[evict_key]
        self._store[key] = value

    def clear(self):
        self._store.clear()
        self.hits = 0
        self.misses = 0

    @property
    def size(self) -> int:
        return len(self._store)


class TTLCache:
    """TTL Cache — items expire after a fixed time-to-live."""

    def __init__(self, capacity: int, ttl: float = 5.0):
        self.capacity = capacity
        self.ttl = ttl
        self._store: dict[str, tuple[str, float]] = {}  # key → (value, expiry)
        self.hits = 0
        self.misses = 0
        self.expirations = 0

    def _evict_expired(self):
        now = time.time()
        expired = [k for k, (_, exp) in self._store.items() if now > exp]
        for k in expired:
            del self._store[k]
            self.expirations += 1

    def get(self, key: str) -> str | None:
        self._evict_expired()
        if key in self._store:
            val, exp = self._store[key]
            if time.time() <= exp:
                self.hits += 1
                return val
            del self._store[key]
            self.expirations += 1
        self.misses += 1
        return None

    def put(self, key: str, value: str):
        self._evict_expired()
        if key not in self._store and len(self._store) >= self.capacity:
            # Evict oldest expiry
            oldest = min(self._store, key=lambda k: self._store[k][1])
            del self._store[oldest]
        self._store[key] = (value, time.time() + self.ttl)

    def clear(self):
        self._store.clear()
        self.hits = 0
        self.misses = 0
        self.expirations = 0

    @property
    def size(self) -> int:
        self._evict_expired()
        return len(self._store)


# ── Cache Manager ──────────────────────────────────────────

CACHE_TYPES = {
    "lru": LRUCache,
    "lfu": LFUCache,
    "fifo": FIFOCache,
    "random": RandomCache,
    "ttl": TTLCache,
}


class CacheManager:
    """Manages multiple cache instances for side-by-side comparison."""

    def __init__(self):
        self.db = SlowDatabase()
        self.caches: dict[str, LRUCache | LFUCache | FIFOCache | RandomCache | TTLCache] = {}
        self._lock = threading.Lock()
        self._request_log: list[dict] = []
        # Default: create one of each with capacity 50
        self.reset()

    def reset(self, capacity: int = 50):
        with self._lock:
            self.caches = {
                "lru": LRUCache(capacity),
                "lfu": LFUCache(capacity),
                "fifo": FIFOCache(capacity),
                "random": RandomCache(capacity),
                "ttl": TTLCache(capacity, ttl=10.0),
            }
            self.db.reset_count()
            self._request_log.clear()

    def lookup(self, key: str) -> dict:
        """Look up a key through all caches simultaneously, compare results."""
        results = {}
        db_val = None
        db_fetched = False

        for name, cache in self.caches.items():
            start = time.time()
            val = cache.get(key)
            if val is not None:
                elapsed = time.time() - start
                results[name] = {"hit": True, "latency_ms": round(elapsed * 1000, 1)}
            else:
                # Cache miss — fetch from DB once, share across caches
                if not db_fetched:
                    db_val = self.db.get(key)
                    db_fetched = True
                elapsed = time.time() - start
                if db_val is not None:
                    cache.put(key, db_val)
                results[name] = {"hit": False, "latency_ms": round(elapsed * 1000, 1)}

        entry = {"key": key, "timestamp": time.time(), "results": results}
        with self._lock:
            self._request_log.append(entry)
            if len(self._request_log) > 200:
                self._request_log = self._request_log[-200:]

        return entry

    def get_stats(self) -> dict:
        stats = {}
        for name, cache in self.caches.items():
            total = cache.hits + cache.misses
            hit_rate = round(cache.hits / total * 100, 1) if total > 0 else 0
            s = {
                "hits": cache.hits,
                "misses": cache.misses,
                "hit_rate": hit_rate,
                "size": cache.size,
                "capacity": cache.capacity,
            }
            if hasattr(cache, "expirations"):
                s["expirations"] = cache.expirations
            stats[name] = s
        stats["db_queries"] = self.db.query_count
        return stats

    def get_log(self, limit: int = 20) -> list[dict]:
        with self._lock:
            return self._request_log[-limit:]
