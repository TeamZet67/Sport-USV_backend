"""Tests for registration, login, ``/users/me`` and role-based access."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.user import User
from app.security import verify_password
from tests.conftest import TEST_PASSWORD, bearer

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
LOGOUT_URL = "/api/v1/auth/logout"
ME_URL = "/api/v1/users/me"
FACILITIES_URL = "/api/v1/facilities"

VALID_REGISTRATION: dict[str, Any] = {
    "email": "pytest.nou@student.usv.ro",
    "password": "ParolaSigura1",
    "firstName": "Ion",
    "lastName": "Popescu",
    "phone": "0740123456",
}

VALID_FACILITY: dict[str, Any] = {
    "name": "Sală auth",
    "type": "GYM",
    "capacity": 5,
    "slotDurationMinutes": 60,
}


def _assert_error(response: Any, status: int) -> dict[str, Any]:
    assert response.status_code == status, response.text
    body = response.json()
    assert body["status"] == status
    assert body["message"]
    assert body["timestamp"]
    return body


# ------------------------------------------------------------- register


def test_register_creates_student(
    client: TestClient, db_session: Session
) -> None:
    """A USV email creates a STUDENT account with a hashed password."""
    response = client.post(REGISTER_URL, json=VALID_REGISTRATION)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["email"] == VALID_REGISTRATION["email"]
    assert body["firstName"] == "Ion"
    assert body["lastName"] == "Popescu"
    assert body["phone"] == "0740123456"
    assert body["role"] == "STUDENT"
    assert isinstance(body["id"], int)
    assert body["createdAt"]
    assert "password" not in body
    assert "passwordHash" not in body

    stored = db_session.execute(
        text("SELECT password_hash FROM users WHERE id = :id"),
        {"id": body["id"]},
    ).scalar_one()
    assert stored != VALID_REGISTRATION["password"]
    assert verify_password(VALID_REGISTRATION["password"], stored)


def test_register_accepts_staff_domain_and_normalises_email(
    client: TestClient,
) -> None:
    """``@usv.ro`` is accepted; the email is trimmed and lower-cased."""
    response = client.post(
        REGISTER_URL,
        json={**VALID_REGISTRATION, "email": "  PyTest.Prof@USV.ro "},
    )
    assert response.status_code == 201, response.text
    assert response.json()["email"] == "pytest.prof@usv.ro"


def test_register_ignores_requested_role(client: TestClient) -> None:
    """Clients cannot register themselves as administrators."""
    response = client.post(
        REGISTER_URL, json={**VALID_REGISTRATION, "role": "ADMIN"}
    )
    assert response.status_code == 201
    assert response.json()["role"] == "STUDENT"


@pytest.mark.parametrize(
    "email",
    [
        "ion@gmail.com",
        "ion@usv.ro.evil.com",
        "ion@stud.usv.ro",
        "ion@student.usv.ro.com",
        "not-an-email",
    ],
)
def test_register_rejects_non_usv_email(
    client: TestClient, email: str
) -> None:
    """Only ``@usv.ro`` / ``@student.usv.ro`` addresses are allowed."""
    response = client.post(
        REGISTER_URL, json={**VALID_REGISTRATION, "email": email}
    )
    body = _assert_error(response, 400)
    assert "email" in body["message"]


def test_register_rejects_short_password(client: TestClient) -> None:
    """Passwords need at least 8 characters."""
    response = client.post(
        REGISTER_URL, json={**VALID_REGISTRATION, "password": "scurt"}
    )
    body = _assert_error(response, 400)
    assert "password" in body["message"]


def test_register_rejects_too_long_password(client: TestClient) -> None:
    """Passwords over bcrypt's 72-byte limit are rejected, not truncated."""
    response = client.post(
        REGISTER_URL, json={**VALID_REGISTRATION, "password": "ă" * 37}
    )
    body = _assert_error(response, 400)
    assert "password" in body["message"]


def test_register_requires_fields(client: TestClient) -> None:
    """Missing required fields are reported as 400."""
    response = client.post(REGISTER_URL, json={"email": "x@usv.ro"})
    body = _assert_error(response, 400)
    for field in ("password", "firstName", "lastName"):
        assert field in body["message"]


def test_register_duplicate_email_returns_409(
    client: TestClient, make_user: Callable[..., User]
) -> None:
    """An email that already has an account (any case) is a conflict."""
    make_user(email="pytest.dup@student.usv.ro")
    response = client.post(
        REGISTER_URL,
        json={**VALID_REGISTRATION, "email": "PyTest.Dup@student.usv.ro"},
    )
    _assert_error(response, 409)


# ---------------------------------------------------------------- login


def test_login_sets_httponly_cookie_and_returns_user(
    client: TestClient, make_user: Callable[..., User]
) -> None:
    """Valid credentials set an HttpOnly JWT cookie; the body has no token."""
    user = make_user(email="pytest.login@student.usv.ro")
    response = client.post(
        LOGIN_URL,
        json={
            "email": "PyTest.Login@student.usv.ro",
            "password": TEST_PASSWORD,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["tokenType"] == "Bearer"
    assert body["expiresIn"] == get_settings().access_token_expire_minutes * 60
    assert body["user"]["id"] == user.id
    assert body["user"]["role"] == "STUDENT"

    assert "accessToken" not in body

    cookie_name = get_settings().auth_cookie_name
    set_cookie = response.headers["set-cookie"].lower()
    assert "httponly" in set_cookie
    assert "samesite=strict" in set_cookie
    claims = jwt.decode(
        response.cookies[cookie_name],
        get_settings().jwt_secret_key,
        algorithms=[get_settings().jwt_algorithm],
    )
    assert claims["sub"] == str(user.id)
    assert claims["role"] == "STUDENT"


def test_register_then_login(client: TestClient) -> None:
    """A newly registered account can log in."""
    client.post(REGISTER_URL, json=VALID_REGISTRATION)
    response = client.post(
        LOGIN_URL,
        json={
            "email": VALID_REGISTRATION["email"],
            "password": VALID_REGISTRATION["password"],
        },
    )
    assert response.status_code == 200, response.text


def test_login_wrong_password_returns_401(
    client: TestClient, make_user: Callable[..., User]
) -> None:
    """A wrong password is rejected with a generic message."""
    user = make_user()
    response = client.post(
        LOGIN_URL, json={"email": user.email, "password": "gresita123"}
    )
    body = _assert_error(response, 401)
    assert body["message"] == "Email sau parolă incorectă."


def test_login_unknown_email_returns_same_401(client: TestClient) -> None:
    """An unknown email gets the same answer as a wrong password."""
    response = client.post(
        LOGIN_URL,
        json={"email": "nimeni@student.usv.ro", "password": TEST_PASSWORD},
    )
    body = _assert_error(response, 401)
    assert body["message"] == "Email sau parolă incorectă."


def test_login_missing_fields_returns_400(client: TestClient) -> None:
    """Login without a password is a validation error."""
    response = client.post(LOGIN_URL, json={"email": "a@usv.ro"})
    _assert_error(response, 400)


# ------------------------------------------------------------- users/me


def test_me_returns_current_user(
    client: TestClient, make_user: Callable[..., User]
) -> None:
    """``/users/me`` returns the profile of the token's owner."""
    user = make_user("ADMIN", "pytest.me@usv.ro")
    response = client.get(ME_URL, headers=bearer(user))
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == user.id
    assert body["email"] == "pytest.me@usv.ro"
    assert body["role"] == "ADMIN"


def test_me_with_cookie_returns_current_user(
    client: TestClient, make_user: Callable[..., User]
) -> None:
    """The cookie set at login authenticates later requests."""
    user = make_user(email="pytest.cookie@student.usv.ro")
    login = client.post(
        LOGIN_URL, json={"email": user.email, "password": TEST_PASSWORD}
    )
    assert login.status_code == 200, login.text
    response = client.get(ME_URL)
    assert response.status_code == 200, response.text
    assert response.json()["id"] == user.id


def test_logout_clears_cookie(
    client: TestClient, make_user: Callable[..., User]
) -> None:
    """After logout the cookie is gone and ``/users/me`` returns 401."""
    user = make_user()
    client.post(
        LOGIN_URL, json={"email": user.email, "password": TEST_PASSWORD}
    )
    response = client.post(LOGOUT_URL)
    assert response.status_code == 204
    assert get_settings().auth_cookie_name not in client.cookies
    _assert_error(client.get(ME_URL), 401)


def test_me_with_garbage_cookie_returns_401(client: TestClient) -> None:
    """A malformed token in the cookie is rejected."""
    client.cookies.set(get_settings().auth_cookie_name, "nu.este.jwt")
    _assert_error(client.get(ME_URL), 401)


def test_me_without_token_returns_401(client: TestClient) -> None:
    """Requests without a token are rejected with 401."""
    response = client.get(ME_URL)
    _assert_error(response, 401)
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_me_with_garbage_token_returns_401(client: TestClient) -> None:
    """A malformed token is rejected."""
    response = client.get(
        ME_URL, headers={"Authorization": "Bearer nu.este.jwt"}
    )
    _assert_error(response, 401)


def test_me_with_expired_token_returns_401(
    client: TestClient, make_user: Callable[..., User]
) -> None:
    """An expired token is rejected."""
    user = make_user()
    settings = get_settings()
    expired = jwt.encode(
        {
            "sub": str(user.id),
            "role": user.role,
            "exp": datetime.now(UTC) - timedelta(minutes=1),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    response = client.get(
        ME_URL, headers={"Authorization": f"Bearer {expired}"}
    )
    _assert_error(response, 401)


def test_me_with_token_signed_by_other_key_returns_401(
    client: TestClient, make_user: Callable[..., User]
) -> None:
    """A token signed with another secret is rejected."""
    user = make_user()
    forged = jwt.encode(
        {
            "sub": str(user.id),
            "role": "ADMIN",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        "o-cheie-falsa-dar-suficient-de-lunga-123456",
        algorithm="HS256",
    )
    response = client.get(
        ME_URL, headers={"Authorization": f"Bearer {forged}"}
    )
    _assert_error(response, 401)


def test_me_for_deleted_user_returns_401(
    client: TestClient, db_session: Session, make_user: Callable[..., User]
) -> None:
    """A token whose user no longer exists is rejected."""
    user = make_user()
    headers = bearer(user)
    db_session.delete(user)
    db_session.flush()
    _assert_error(client.get(ME_URL, headers=headers), 401)


# ------------------------------------------------------- role-based access


def test_facility_list_is_public(client: TestClient) -> None:
    """The facility catalogue can be read without logging in."""
    assert client.get(FACILITIES_URL).status_code == 200


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", FACILITIES_URL),
        ("put", f"{FACILITIES_URL}/1"),
        ("delete", f"{FACILITIES_URL}/1"),
    ],
)
def test_facility_writes_require_login(
    client: TestClient, method: str, path: str
) -> None:
    """Anonymous users cannot change facilities."""
    response = client.request(method, path, json=VALID_FACILITY)
    _assert_error(response, 401)


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", FACILITIES_URL),
        ("put", f"{FACILITIES_URL}/1"),
        ("delete", f"{FACILITIES_URL}/1"),
    ],
)
def test_facility_writes_forbidden_for_students(
    client: TestClient,
    student_headers: dict[str, str],
    method: str,
    path: str,
) -> None:
    """Students get 403 on administrator-only operations."""
    response = client.request(
        method, path, json=VALID_FACILITY, headers=student_headers
    )
    _assert_error(response, 403)


def test_facility_create_allowed_for_admin(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Administrators can create facilities."""
    response = client.post(
        FACILITIES_URL, json=VALID_FACILITY, headers=admin_headers
    )
    assert response.status_code == 201, response.text


def test_role_is_read_from_database_not_token(
    client: TestClient, db_session: Session, make_user: Callable[..., User]
) -> None:
    """Demoting an admin takes effect even for tokens issued before."""
    admin = make_user("ADMIN", "pytest.demoted@usv.ro")
    headers = bearer(admin)
    admin.role = "STUDENT"
    db_session.flush()
    response = client.post(
        FACILITIES_URL, json=VALID_FACILITY, headers=headers
    )
    _assert_error(response, 403)


def _raw_bearer(token: str | None) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_logout_revokes_the_token(
    client: TestClient, make_user: Callable[..., User]
) -> None:
    """A token copied before logout no longer works after it (KAN-59)."""
    user = make_user()
    client.post(
        LOGIN_URL, json={"email": user.email, "password": TEST_PASSWORD}
    )
    token = client.cookies.get(get_settings().auth_cookie_name)
    assert client.get(ME_URL, headers=_raw_bearer(token)).status_code == 200

    assert client.post(LOGOUT_URL).status_code == 204
    _assert_error(client.get(ME_URL, headers=_raw_bearer(token)), 401)


def test_logout_with_bearer_revokes_only_that_token(
    client: TestClient, make_user: Callable[..., User]
) -> None:
    """Other sessions of the same user stay valid after one logout."""
    user = make_user()
    tokens = []
    for _ in range(2):
        client.post(
            LOGIN_URL, json={"email": user.email, "password": TEST_PASSWORD}
        )
        tokens.append(client.cookies.get(get_settings().auth_cookie_name))
        client.cookies.clear()
    assert tokens[0] != tokens[1]

    client.post(LOGOUT_URL, headers=_raw_bearer(tokens[0]))
    _assert_error(client.get(ME_URL, headers=_raw_bearer(tokens[0])), 401)
    assert (
        client.get(ME_URL, headers=_raw_bearer(tokens[1])).status_code == 200
    )


def test_logout_without_token_is_harmless(client: TestClient) -> None:
    """Logging out with no session or a garbage token still returns 204."""
    assert client.post(LOGOUT_URL).status_code == 204
    response = client.post(LOGOUT_URL, headers=_raw_bearer("garbage"))
    assert response.status_code == 204
