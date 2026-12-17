from app.services.rate_limit import LoginRateLimiter


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def make_limiter(clock: FakeClock) -> LoginRateLimiter:
    return LoginRateLimiter(max_attempts=3, window_seconds=60, clock=clock)


def test_blocks_after_max_failures() -> None:
    limiter = make_limiter(FakeClock())

    for _ in range(2):
        limiter.record_failure("k")
    assert not limiter.is_blocked("k")

    limiter.record_failure("k")
    assert limiter.is_blocked("k")


def test_failures_expire_after_window() -> None:
    clock = FakeClock()
    limiter = make_limiter(clock)
    for _ in range(3):
        limiter.record_failure("k")

    clock.now += 61

    assert not limiter.is_blocked("k")


def test_keys_are_independent() -> None:
    limiter = make_limiter(FakeClock())
    for _ in range(3):
        limiter.record_failure("a")

    assert limiter.is_blocked("a")
    assert not limiter.is_blocked("b")


def test_reset_clears_failures() -> None:
    limiter = make_limiter(FakeClock())
    for _ in range(3):
        limiter.record_failure("k")

    limiter.reset("k")

    assert not limiter.is_blocked("k")
