import time
from collections import deque
from collections.abc import Callable

_MAX_TRACKED_KEYS = 10_000


class LoginRateLimiter:
    """In-memory sliding-window limiter for failed logins (per process)."""

    def __init__(
        self,
        max_attempts: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_attempts = max_attempts
        self._window = window_seconds
        self._clock = clock
        self._failures: dict[str, deque[float]] = {}

    def is_blocked(self, key: str) -> bool:
        failures = self._failures.get(key)
        if failures is None:
            return False
        self._prune(failures)
        if not failures:
            del self._failures[key]
            return False
        return len(failures) >= self._max_attempts

    def record_failure(self, key: str) -> None:
        if len(self._failures) >= _MAX_TRACKED_KEYS:
            self._purge_expired()
        self._failures.setdefault(key, deque()).append(self._clock())

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)

    def _prune(self, failures: deque[float]) -> None:
        cutoff = self._clock() - self._window
        while failures and failures[0] <= cutoff:
            failures.popleft()

    def _purge_expired(self) -> None:
        for key in list(self._failures):
            self.is_blocked(key)
