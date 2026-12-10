"""Shared fixtures: a test client bound to a rolled-back transaction."""

from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app
from app.models.user import User
from app.rate_limit import login_limiter
from app.security import (
    create_access_token,
    hash_password,
    revoked_tokens,
)


@pytest.fixture(autouse=True)
def _reset_login_limiter() -> Iterator[None]:
    """Start every test with no failed logins and no revoked tokens."""
    login_limiter.reset_all()
    revoked_tokens.clear()
    yield
    login_limiter.reset_all()
    revoked_tokens.clear()


@pytest.fixture
def db_session() -> Iterator[Session]:
    """Open a session whose changes are rolled back after the test.

    Commits made by the application become savepoints inside an outer
    transaction, so nothing written by a test stays in the database.
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        session = Session(
            bind=connection,
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
        )
        try:
            yield session
        finally:
            session.close()
            transaction.rollback()


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    """Return a test client that uses the transactional session."""

    def override_get_db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


TEST_PASSWORD = "Parola-Test-123"
_TEST_PASSWORD_HASH = hash_password(TEST_PASSWORD)


@pytest.fixture
def make_user(db_session: Session) -> Callable[..., User]:
    """Return a factory that inserts a user with ``TEST_PASSWORD``."""
    counter = 0

    def factory(role: str = "STUDENT", email: str | None = None) -> User:
        nonlocal counter
        counter += 1
        user = User(
            email=email or f"pytest.{role.lower()}{counter}@student.usv.ro",
            password_hash=_TEST_PASSWORD_HASH,
            first_name="Py",
            last_name="Test",
            role=role,
        )
        db_session.add(user)
        db_session.flush()
        return user

    return factory


def bearer(user: User) -> dict[str, str]:
    """Build the ``Authorization`` header for a user."""
    return {
        "Authorization": f"Bearer {create_access_token(user.id, user.role)}"
    }


@pytest.fixture
def admin_headers(make_user: Callable[..., User]) -> dict[str, str]:
    """Return headers authenticating an administrator."""
    return bearer(make_user("ADMIN", "pytest.admin@usv.ro"))


@pytest.fixture
def student_headers(make_user: Callable[..., User]) -> dict[str, str]:
    """Return headers authenticating a student."""
    return bearer(make_user("STUDENT"))
