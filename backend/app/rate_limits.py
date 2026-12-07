"""Small single-process rate limiter for the demo. Use an edge/WAF or Redis in multi-worker deployments."""
from __future__ import annotations

import time
from collections import defaultdict, deque
from fastapi import HTTPException, Request

_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def enforce_rate_limit(request: Request, key: str, limit: int, window_seconds: int) -> None:
    now = time.monotonic()
    identity = request.client.host if request.client else "unknown"
    bucket_key = f"{key}:{identity}"
    bucket = _BUCKETS[bucket_key]
    while bucket and now - bucket[0] > window_seconds:
        bucket.popleft()
    if len(bucket) >= limit:
        raise HTTPException(429, f"Too many {key} requests. Wait before trying again.", headers={"Retry-After": str(window_seconds)})
    bucket.append(now)


def reset_rate_limit(key: str, request: Request) -> None:
    identity = request.client.host if request.client else "unknown"
    _BUCKETS.pop(f"{key}:{identity}", None)
