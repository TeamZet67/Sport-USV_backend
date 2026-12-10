"""Limit of failed login attempts (protection against password guessing)."""

import math
import threading
import time
from collections import deque
from collections.abc import Callable

from app.config import get_settings


class LoginAttemptLimiter:
    """Count failed logins per key in a sliding time window.

    The key combines the email and the client IP, so an attacker cannot
    lock a student out from another network, and guessing one account
    from one address is slowed down. The counts live in memory: they are
    lost on restart and are per process, which fits the single-instance
    deployment of the application.
    """

    def __init__(
        self,
        max_failures: int,
        window_seconds: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Allow ``max_failures`` failures per key every ``window_seconds``."""
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._clock = clock
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> deque[float]:
        attempts = self._failures.setdefault(key, deque())
        while attempts and attempts[0] <= now - self.window_seconds:
            attempts.popleft()
        return attempts

    def retry_after(self, key: str) -> int:
        """Return the seconds to wait before the next try (0 = allowed)."""
        with self._lock:
            now = self._clock()
            attempts = self._recent(key, now)
            if len(attempts) < self.max_failures:
                if not attempts:
                    self._failures.pop(key, None)
                return 0
            return max(1, math.ceil(attempts[0] + self.window_seconds - now))

    def record_failure(self, key: str) -> None:
        """Count one failed login for the key."""
        with self._lock:
            now = self._clock()
            self._recent(key, now).append(now)

    def reset(self, key: str) -> None:
        """Forget the failures of a key after a successful login."""
        with self._lock:
            self._failures.pop(key, None)

    def reset_all(self) -> None:
        """Forget every recorded failure."""
        with self._lock:
            self._failures.clear()


def login_key(email: str, client_ip: str | None) -> str:
    """Return the limiter key for an email and a client address."""
    return f"{email.strip().lower()}|{client_ip or '-'}"


def too_many_attempts_message(retry_after_seconds: int) -> str:
    """Return the user-facing message for a blocked login."""
    minutes = max(1, math.ceil(retry_after_seconds / 60))
    unit = "minut" if minutes == 1 else "minute"
    return (
        "Prea multe încercări de autentificare eșuate. "
        f"Încercați din nou peste {minutes} {unit}."
    )


_settings = get_settings()
login_limiter = LoginAttemptLimiter(
    max_failures=_settings.login_max_failures,
    window_seconds=_settings.login_window_seconds,
)
