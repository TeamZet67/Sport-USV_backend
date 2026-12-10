"""Create the administrator account, or reset its password (KAN-64).

Registration through the API always creates students, so the first
administrator is created at installation::

    python -m scripts.create_admin --email admin.sport@usv.ro \
        --first-name Admin --last-name Sport

The password is asked twice (it is not echoed). For automated installs it
can come from the ``ADMIN_PASSWORD`` environment variable instead. Running
the script again for an existing email resets its password and makes the
account an administrator.
"""

import argparse
import getpass
import os
import sys
from dataclasses import dataclass

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import RegisterRequest, UserRole
from app.security import hash_password


@dataclass(frozen=True)
class AdminResult:
    """Outcome of the script: the account and whether it is new."""

    user: User
    created: bool


def create_or_update_admin(
    db: Session,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
) -> AdminResult:
    """Create the administrator, or reset an existing account to one.

    The email and the password follow the same rules as registration
    (USV domain, 8 to 72 bytes). Raises ``ValueError`` with a Romanian
    message when they do not.
    """
    try:
        data = RegisterRequest(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
        )
    except ValidationError as error:
        fields = ", ".join(str(issue["loc"][-1]) for issue in error.errors())
        raise ValueError(f"Date invalide: {fields}.") from error

    user = UserRepository(db).find_by_email(data.email)
    created = user is None
    if user is None:
        user = User(email=data.email)
        db.add(user)
    user.password_hash = hash_password(data.password)
    user.first_name = data.first_name
    user.last_name = data.last_name
    user.role = UserRole.ADMIN
    db.commit()
    return AdminResult(user=user, created=created)


def _read_password() -> str:
    from_env = os.environ.get("ADMIN_PASSWORD")
    if from_env:
        return from_env
    password = getpass.getpass("Parola administratorului: ")
    if getpass.getpass("Repetați parola: ") != password:
        raise ValueError("Parolele nu coincid.")
    return password


def main(argv: list[str] | None = None) -> int:
    """Run the script; return the process exit code."""
    parser = argparse.ArgumentParser(
        description="Creează contul de administrator sau îi resetează parola."
    )
    parser.add_argument("--email", required=True)
    parser.add_argument("--first-name", default="Administrator")
    parser.add_argument("--last-name", default="Sport")
    args = parser.parse_args(argv)
    try:
        password = _read_password()
        with SessionLocal() as db:
            result = create_or_update_admin(
                db, args.email, password, args.first_name, args.last_name
            )
    except ValueError as error:
        print(f"Eroare: {error}", file=sys.stderr)
        return 1
    action = "creat" if result.created else "actualizat"
    print(f"Contul de administrator {result.user.email} a fost {action}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
