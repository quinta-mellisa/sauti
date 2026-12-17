"""Tiny in-memory sliding-window rate limit per user (enough for one server process)."""
import time
from collections import defaultdict, deque

_hits = defaultdict(deque)


def allow(key: str, limit: int = 20, window: int = 60) -> bool:
    now = time.monotonic()
    q = _hits[key]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True


def reset():
    _hits.clear()
