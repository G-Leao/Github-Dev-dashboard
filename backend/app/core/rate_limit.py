"""Rate limiting em memória (janela deslizante). Adequado para uma única instância;
com várias instâncias, trocar o armazenamento por Redis ou Postgres."""

import time
from collections import defaultdict, deque

from app.core.errors import AppError


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._last_purge = time.monotonic()

    def check(self, key: str, limit: int, window: float = 60.0) -> int | None:
        """Registra uma requisição. Devolve None se permitida, ou segundos até liberar."""
        now = time.monotonic()
        hits = self._hits[key]
        while hits and now - hits[0] >= window:
            hits.popleft()
        if len(hits) >= limit:
            return max(1, int(window - (now - hits[0])) + 1)
        hits.append(now)
        self._purge(now, window)
        return None

    def _purge(self, now: float, window: float) -> None:
        if now - self._last_purge < 300:
            return
        self._last_purge = now
        for key in [k for k, h in self._hits.items() if not h or now - h[-1] >= window]:
            del self._hits[key]

    def reset(self) -> None:
        self._hits.clear()


limiter = SlidingWindowLimiter()


def enforce(key: str, limit: int, window: float = 60.0) -> None:
    retry = limiter.check(key, limit, window)
    if retry is not None:
        raise AppError(
            "RATE_LIMITED",
            "Muitas requisições. Aguarde um instante e tente de novo.",
            429,
            headers={"Retry-After": str(retry)},
            extra={"retry_after": retry},
        )
