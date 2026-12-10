"""Tests for the limit of failed login attempts (KAN-58)."""

from collections.abc import Callable

from fastapi.testclient import TestClient

from app.models.user import User
from app.rate_limit import LoginAttemptLimiter, login_limiter
from tests.conftest import TEST_PASSWORD

LOGIN_URL = "/api/v1/auth/login"


def _fail(client: TestClient, email: str) -> int:
    response = client.post(
        LOGIN_URL, json={"email": email, "password": "Gresita123!"}
    )
    return response.status_code


def test_login_blocked_after_max_failures(
    client: TestClient, make_user: Callable[..., User]
) -> None:
    """The attempt after the limit gets 429, even with the right password."""
    user = make_user()
    codes = [_fail(client, user.email) for _ in range(5)]
    assert codes == [401] * 5

    response = client.post(
        LOGIN_URL, json={"email": user.email, "password": TEST_PASSWORD}
    )
    assert response.status_code == 429
    body = response.json()
    assert body["message"].startswith("Prea multe încercări")
    assert 0 < int(response.headers["Retry-After"]) <= 300


def test_successful_login_resets_the_count(
    client: TestClient, make_user: Callable[..., User]
) -> None:
    """Failures before a successful login are forgotten."""
    user = make_user()
    for _ in range(4):
        assert _fail(client, user.email) == 401
    ok = client.post(
        LOGIN_URL, json={"email": user.email, "password": TEST_PASSWORD}
    )
    assert ok.status_code == 200
    assert [_fail(client, user.email) for _ in range(5)] == [401] * 5


def test_limit_is_per_account(
    client: TestClient, make_user: Callable[..., User]
) -> None:
    """Blocking one email does not block another account."""
    blocked, other = make_user(), make_user()
    for _ in range(5):
        _fail(client, blocked.email)
    assert _fail(client, blocked.email) == 429
    response = client.post(
        LOGIN_URL, json={"email": other.email, "password": TEST_PASSWORD}
    )
    assert response.status_code == 200


def test_email_case_shares_the_counter(
    client: TestClient, make_user: Callable[..., User]
) -> None:
    """Changing the email's case does not bypass the limit."""
    user = make_user()
    for _ in range(5):
        _fail(client, user.email.upper())
    assert _fail(client, user.email) == 429


def test_failures_expire_after_the_window() -> None:
    """Old failures stop counting once the window has passed."""
    now = [1000.0]
    limiter = LoginAttemptLimiter(3, 60, clock=lambda: now[0])
    for _ in range(3):
        limiter.record_failure("k")
    assert limiter.retry_after("k") == 60
    now[0] += 30
    assert limiter.retry_after("k") == 30
    now[0] += 30
    assert limiter.retry_after("k") == 0


def test_module_limiter_uses_settings() -> None:
    """The shared limiter allows 5 failures in 5 minutes by default."""
    assert login_limiter.max_failures == 5
    assert login_limiter.window_seconds == 300
