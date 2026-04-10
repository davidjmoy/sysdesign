"""Rate limiter implementations: Token Bucket and Sliding Window."""

import time
import threading


class TokenBucket:
    """Token bucket rate limiter.

    Tokens are added at a fixed rate. Each request consumes one token.
    If no tokens are available, the request is rejected.
    """

    def __init__(self, rate: float = 1.0, capacity: int = 1):
        self.rate = rate          # tokens per second
        self.capacity = capacity  # max burst size
        self._tokens = float(capacity)
        self._last_refill = time.monotonic()
        self._lock = threading.Lock()

    def allow(self) -> dict:
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_refill
            self._tokens = min(self.capacity, self._tokens + elapsed * self.rate)
            self._last_refill = now

            if self._tokens >= 1.0:
                self._tokens -= 1.0
                return {
                    "allowed": True,
                    "tokens_remaining": round(self._tokens, 2),
                    "retry_after": None,
                }
            else:
                wait = (1.0 - self._tokens) / self.rate
                return {
                    "allowed": False,
                    "tokens_remaining": 0,
                    "retry_after": round(wait, 2),
                }

    @property
    def tokens(self) -> float:
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_refill
            return min(self.capacity, self._tokens + elapsed * self.rate)

    def summary(self) -> dict:
        return {
            "algorithm": "token_bucket",
            "rate": self.rate,
            "capacity": self.capacity,
            "tokens_remaining": round(self.tokens, 2),
        }


class SlidingWindowCounter:
    """Sliding window counter rate limiter.

    Tracks request counts in the current and previous window,
    using weighted overlap for smooth limiting.
    """

    def __init__(self, limit: int = 1, window_seconds: float = 1.0):
        self.limit = limit
        self.window = window_seconds
        self._current_count = 0
        self._previous_count = 0
        self._current_start = time.monotonic()
        self._lock = threading.Lock()

    def _advance_window(self, now: float):
        elapsed = now - self._current_start
        if elapsed >= self.window * 2:
            self._previous_count = 0
            self._current_count = 0
            self._current_start = now
        elif elapsed >= self.window:
            self._previous_count = self._current_count
            self._current_count = 0
            self._current_start += self.window

    def allow(self) -> dict:
        with self._lock:
            now = time.monotonic()
            self._advance_window(now)

            elapsed_in_window = now - self._current_start
            weight = 1.0 - (elapsed_in_window / self.window)
            estimated = self._previous_count * weight + self._current_count

            if estimated < self.limit:
                self._current_count += 1
                return {
                    "allowed": True,
                    "estimated_count": round(estimated + 1, 2),
                    "limit": self.limit,
                    "retry_after": None,
                }
            else:
                remaining = self.window - elapsed_in_window
                return {
                    "allowed": False,
                    "estimated_count": round(estimated, 2),
                    "limit": self.limit,
                    "retry_after": round(remaining, 2),
                }

    def summary(self) -> dict:
        return {
            "algorithm": "sliding_window_counter",
            "limit": self.limit,
            "window_seconds": self.window,
        }


class RateLimiterStore:
    """Per-key rate limiters (e.g., per IP)."""

    def __init__(self, algorithm: str = "token_bucket", rate: float = 1.0,
                 capacity: int = 1, limit: int = 1, window: float = 1.0):
        self.algorithm = algorithm
        self.rate = rate
        self.capacity = capacity
        self.limit = limit
        self.window = window
        self._limiters: dict[str, TokenBucket | SlidingWindowCounter] = {}
        self._lock = threading.Lock()

    def get_limiter(self, key: str) -> TokenBucket | SlidingWindowCounter:
        with self._lock:
            if key not in self._limiters:
                if self.algorithm == "sliding_window":
                    self._limiters[key] = SlidingWindowCounter(
                        limit=self.limit, window_seconds=self.window
                    )
                else:
                    self._limiters[key] = TokenBucket(
                        rate=self.rate, capacity=self.capacity
                    )
            return self._limiters[key]

    def check(self, key: str) -> dict:
        limiter = self.get_limiter(key)
        result = limiter.allow()
        result["key"] = key
        result["algorithm"] = self.algorithm
        return result
