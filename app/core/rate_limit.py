"""In-process per-client rate limiter (independent of Judge0 Redis)."""

from collections import defaultdict, deque
from threading import Lock
from time import monotonic
from typing import Deque, Dict, Tuple


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by (client id, feature)."""

    def __init__(self) -> None:
        self._events: Dict[Tuple[int, str], Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(
        self,
        client_id: int,
        limit_per_minute: int,
        *,
        feature: str = "execution",
    ) -> bool:
        if limit_per_minute <= 0:
            return False

        now = monotonic()
        window_start = now - 60.0
        key = (client_id, feature)

        with self._lock:
            bucket = self._events[key]
            while bucket and bucket[0] < window_start:
                bucket.popleft()

            if len(bucket) >= limit_per_minute:
                return False

            bucket.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


rate_limiter = SlidingWindowRateLimiter()
