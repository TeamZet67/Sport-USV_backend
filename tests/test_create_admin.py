"""Tests for the administrator setup script (KAN-64)."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import User
from scripts.create_admin import create_or_update_admin

LOGIN_URL = "/api/v1/auth/login"
PASSWORD = "Admin-Parola-2026"


def test_creates_an_admin_who_can_log_in(
    client: TestClient, db_session: Session
) -> None:
    """A new administrator is created and can log in."""
    result = create_or_update_admin(
        db_session, " Sef.Sport@USV.ro ", PASSWORD, "Ana", "Sef"
    )
    assert result.created
    assert result.user.email == "sef.sport@usv.ro"
    assert result.user.role == "ADMIN"

    response = client.post(
        LOGIN_URL, json={"email": "sef.sport@usv.ro", "password": PASSWORD}
    )
    assert response.status_code == 200
    assert response.json()["user"]["role"] == "ADMIN"


def test_existing_account_is_promoted_and_password_reset(
    client: TestClient,
    db_session: Session,
    make_user: Callable[..., User],
) -> None:
    """Running it for an existing email resets the password and role."""
    student = make_user()
    result = create_or_update_admin(
        db_session, student.email, PASSWORD, "Ion", "Admin"
    )
    assert not result.created
    assert result.user.id == student.id
    assert result.user.role == "ADMIN"
    response = client.post(
        LOGIN_URL, json={"email": student.email, "password": PASSWORD}
    )
    assert response.status_code == 200


@pytest.mark.parametrize(
    ("email", "password", "field"),
    [
        ("admin@gmail.com", PASSWORD, "email"),
        ("admin.nou@usv.ro", "scurta", "password"),
    ],
)
def test_rejects_invalid_email_or_password(
    db_session: Session, email: str, password: str, field: str
) -> None:
    """The registration rules apply to the administrator too."""
    with pytest.raises(ValueError, match=field):
        create_or_update_admin(db_session, email, password, "A", "B")
