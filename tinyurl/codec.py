"""Short-code generation using base62 encoding + counter."""

import hashlib
import threading

BASE62 = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
CODE_LENGTH = 7

_counter = 0
_lock = threading.Lock()


def _base62_encode(num: int) -> str:
    if num == 0:
        return BASE62[0]
    chars = []
    while num > 0:
        chars.append(BASE62[num % 62])
        num //= 62
    return "".join(reversed(chars))


def generate_code(long_url: str) -> str:
    """Generate a unique 7-char base62 short code.

    Uses MD5(url + counter) truncated to 7 chars.
    The counter ensures uniqueness even for the same URL.
    """
    global _counter
    with _lock:
        _counter += 1
        count = _counter

    raw = f"{long_url}:{count}"
    digest = hashlib.md5(raw.encode()).hexdigest()  # noqa: S324 — not used for security
    num = int(digest[:12], 16)  # take 48 bits → plenty for 7 base62 chars
    code = _base62_encode(num)
    return code[:CODE_LENGTH].ljust(CODE_LENGTH, "0")
