"""In-process per-client rate limiter (independent of Judge0 Redis).

Note: limits are process-local. With UVICORN_WORKERS>1, effective RPM multiplies
unless an edge gateway or Redis-backed limiter is added (tracked as residual risk).
"""

from __future__ import annotations

import hashlib
from collections import defaultdict, deque
from threading import Lock
from time import monotonic
from typing import Deque, Dict, Tuple, Union

BucketKey = Tuple[str, str]


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by (subject, feature)."""

    def __init__(self) -> None:
        self._events: Dict[BucketKey, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(
        self,
        client_id: Union[int, str],
        limit_per_minute: int,
        *,
        feature: str = "execution",
    ) -> bool:
        if limit_per_minute <= 0:
            return False

        now = monotonic()
        window_start = now - 60.0
        key: BucketKey = (str(client_id), feature)

        with self._lock:
            bucket = self._events[key]
            while bucket and bucket[0] < window_start:
                bucket.popleft()

            if len(bucket) >= limit_per_minute:
                return False

            bucket.append(now)
            return True

    def allow_ip(
        self,
        ip: str,
        limit_per_minute: int,
        *,
        feature: str,
    ) -> bool:
        """Rate-limit by client IP (auth endpoints). Empty IP collapses to 'unknown'."""
        subject = (ip or "unknown").strip() or "unknown"
        return self.allow(subject, limit_per_minute, feature=feature)

    def allow_email(
        self,
        email: str,
        limit_per_minute: int,
        *,
        feature: str,
    ) -> bool:
        """Rate-limit by normalized email without logging the address in the key store beyond hash."""
        normalized = (email or "").strip().lower()
        digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:32] if normalized else "empty"
        return self.allow(digest, limit_per_minute, feature=feature)

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


rate_limiter = SlidingWindowRateLimiter()
