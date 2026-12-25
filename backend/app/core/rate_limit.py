"""In-memory sliding-window rate limiter cho các endpoint tìm kiếm và upload ảnh (#248)."""

from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass
import ipaddress
import math
from threading import Lock
import time
from typing import Literal

from fastapi import Request, Response

from app.core.config import Settings
from app.core.errors import api_error

RATE_LIMIT_ERROR_CODE = "RATE_LIMITED"
RATE_LIMIT_ERROR_MESSAGE = "Quá nhiều yêu cầu tìm kiếm. Vui lòng thử lại sau."
RATE_LIMIT_HEADERS = (
    "Retry-After",
    "X-RateLimit-Limit",
    "X-RateLimit-Remaining",
    "X-RateLimit-Reset",
)


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int
    reset_after: int


class SearchRateLimiter:
    """Thread-safe sliding window per (bucket, client_key), bounded memory, no external service."""

    def __init__(
        self,
        *,
        enabled: bool = True,
        window_seconds: int = 60,
        text_limit: int = 60,
        image_limit: int = 20,
        trust_proxy_headers: bool = False,
        clock: Callable[[], float] = time.monotonic,
        max_keys: int = 4096,
    ):
        if window_seconds < 1 or text_limit < 1 or image_limit < 1 or max_keys < 1:
            raise ValueError("Rate limit parameters must be positive integers.")
        self.enabled = enabled
        self.window_seconds = window_seconds
        self.text_limit = text_limit
        self.image_limit = image_limit
        self.trust_proxy_headers = trust_proxy_headers
        self._clock = clock
        self._max_keys = max_keys
        self._lock = Lock()
        self._buckets: OrderedDict[tuple[str, str], deque[float]] = OrderedDict()

    def client_key(self, request: Request) -> str:
        if self.trust_proxy_headers:
            forwarded = request.headers.get("x-forwarded-for")
            if forwarded:
                candidate = forwarded.split(",", 1)[0].strip()
                try:
                    return str(ipaddress.ip_address(candidate))
                except ValueError:
                    pass
        if request.client is not None and request.client.host:
            return request.client.host
        return "unknown"

    def check(self, bucket: Literal["text", "image"], key: str) -> RateLimitDecision:
        limit = self.text_limit if bucket == "text" else self.image_limit
        bucket_key = (bucket, key)
        with self._lock:
            now = self._clock()
            cutoff = now - self.window_seconds
            timestamps = self._buckets.get(bucket_key)
            if timestamps is not None:
                while timestamps and timestamps[0] <= cutoff:
                    timestamps.popleft()
                if not timestamps:
                    del self._buckets[bucket_key]
                    timestamps = None
            if timestamps is not None and len(timestamps) >= limit:
                self._buckets.move_to_end(bucket_key)
                retry_after = max(1, math.ceil((timestamps[0] + self.window_seconds) - now))
                return RateLimitDecision(
                    allowed=False,
                    limit=limit,
                    remaining=0,
                    retry_after=retry_after,
                    reset_after=retry_after,
                )
            if timestamps is None:
                self._prune_if_needed(cutoff)
                timestamps = deque()
                self._buckets[bucket_key] = timestamps
            else:
                self._buckets.move_to_end(bucket_key)
            timestamps.append(now)
            remaining = limit - len(timestamps)
            reset_after = max(1, math.ceil((timestamps[0] + self.window_seconds) - now))
            return RateLimitDecision(
                allowed=True,
                limit=limit,
                remaining=remaining,
                retry_after=0,
                reset_after=reset_after,
            )

    def _prune_if_needed(self, cutoff: float) -> None:
        if len(self._buckets) < self._max_keys:
            return
        expired = [
            bucket_key
            for bucket_key, timestamps in self._buckets.items()
            if not timestamps or timestamps[-1] <= cutoff
        ]
        for bucket_key in expired:
            del self._buckets[bucket_key]
        while len(self._buckets) >= self._max_keys:
            self._buckets.popitem(last=False)


def build_search_rate_limiter(settings: Settings) -> SearchRateLimiter:
    return SearchRateLimiter(
        enabled=settings.rate_limit_enabled,
        window_seconds=settings.rate_limit_window_seconds,
        text_limit=settings.rate_limit_text_requests,
        image_limit=settings.rate_limit_image_requests,
        trust_proxy_headers=settings.rate_limit_trust_proxy_headers,
    )


def _enforce(request: Request, response: Response, bucket: Literal["text", "image"]) -> None:
    limiter: SearchRateLimiter | None = getattr(request.app.state, "rate_limiter", None)
    if limiter is None or not limiter.enabled:
        return
    decision = limiter.check(bucket, limiter.client_key(request))
    headers = {
        "X-RateLimit-Limit": str(decision.limit),
        "X-RateLimit-Remaining": str(decision.remaining),
        "X-RateLimit-Reset": str(decision.reset_after),
    }
    if not decision.allowed:
        raise api_error(
            429,
            RATE_LIMIT_ERROR_CODE,
            RATE_LIMIT_ERROR_MESSAGE,
            headers={**headers, "Retry-After": str(decision.retry_after)},
        )
    for name, value in headers.items():
        response.headers[name] = value


def enforce_text_rate_limit(request: Request, response: Response) -> None:
    _enforce(request, response, "text")


def enforce_image_rate_limit(request: Request, response: Response) -> None:
    _enforce(request, response, "image")
