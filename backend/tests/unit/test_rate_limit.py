"""The per-user search limit."""

from app.api.rate_limit import RateLimiter


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_calls_up_to_the_limit_are_allowed() -> None:
    limiter = RateLimiter(3, Clock())

    assert [limiter.allow("u1") for _ in range(4)] == [True, True, True, False]


def test_each_user_has_their_own_count() -> None:
    limiter = RateLimiter(1, Clock())

    assert limiter.allow("u1") is True
    assert limiter.allow("u2") is True
    assert limiter.allow("u1") is False


def test_old_calls_stop_counting_after_a_minute() -> None:
    clock = Clock()
    limiter = RateLimiter(1, clock)

    assert limiter.allow("u1") is True
    clock.now = 59.0
    assert limiter.allow("u1") is False
    clock.now = 60.0
    assert limiter.allow("u1") is True
