"""Kampüs360 bellek içi kayan pencere hız sınırlandırma (IOG-05) modülü."""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import current_app, g, jsonify, request


class SlidingWindowRateLimiter:
    """İş parçacığı güvenli, harici bağımlılıksız kayan pencere hız sınırlandırıcı."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[tuple[str, str], deque[float]] = {}

    def check(self, scope: str, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        """İsteğe izin verilip verilmediğini ve gerekirse `Retry-After` süresini döndürür."""
        if limit <= 0 or window_seconds <= 0:
            return True, 0

        now = time.monotonic()
        cutoff = now - float(window_seconds)
        bucket_key = (scope, key)

        with self._lock:
            dq = self._buckets.get(bucket_key)
            if dq is None:
                dq = deque()
                self._buckets[bucket_key] = dq

            while dq and dq[0] <= cutoff:
                dq.popleft()

            if len(dq) >= limit:
                retry_after = max(1, math.ceil(dq[0] + float(window_seconds) - now))
                return False, retry_after

            dq.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


limiter = SlidingWindowRateLimiter()


def reset_rate_limiter() -> None:
    """Tüm hız sınırlandırma sayaçlarını sıfırlar (testler ve bakım için)."""
    limiter.reset()


def _resolve_client_key(per_user: bool) -> str:
    if per_user:
        user = getattr(g, "current_user", None)
        if isinstance(user, dict) and user.get("id") is not None:
            return f"user:{user['id']}"
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    remote = forwarded or (request.remote_addr or "local")
    return f"ip:{remote}"


def rate_limit(
    scope: str,
    max_config_key: str,
    window_config_key: str,
    *,
    per_user: bool = False,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Yapılandırma tabanlı hız sınırlandırma dekoratörü (`429` + `Retry-After`)."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            if not current_app.config.get("RATE_LIMIT_ENABLED", True):
                return fn(*args, **kwargs)

            limit = int(current_app.config.get(max_config_key, 15))
            window_seconds = int(current_app.config.get(window_config_key, 60))
            key = _resolve_client_key(per_user=per_user)
            allowed, retry_after = limiter.check(scope, key, limit, window_seconds)
            if not allowed:
                resp = jsonify(
                    {
                        "error": (
                            "Çok fazla istek gönderildi. "
                            "Lütfen kısa bir süre sonra tekrar deneyiniz."
                        )
                    }
                )
                resp.status_code = 429
                resp.headers["Retry-After"] = str(retry_after)
                return resp

            return fn(*args, **kwargs)

        return wrapper

    return decorator
