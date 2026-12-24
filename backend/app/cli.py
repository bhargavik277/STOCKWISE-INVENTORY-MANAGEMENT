"""Command-line tools for Stockwise.

Use this module to create the initial ADMIN account. There is no automatic
admin creation on startup and no public admin registration endpoint.

Example:
    python -m app.cli create-admin --full-name "Root Admin" --email admin@example.com

The password is read from the terminal without echo. It is never accepted as
a command-line argument and never printed.
"""

import argparse
import getpass
import sys

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User, UserRole
from app.schemas.user import UserCreate
from app.services import auth_service

DUPLICATE_EMAIL_MESSAGE = "An account with this email already exists."


def _validation_message(exc: ValidationError) -> str:
    """Build a safe error message without echoing submitted input values."""
    parts = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error.get("loc", ()))
        message = error.get("msg", "Invalid value.")
        parts.append(f"{location}: {message}" if location else message)
    return "; ".join(parts)


def create_initial_admin(
    db: Session, *, full_name: str, email: str, password: str
) -> User:
    """Validate input and create an ADMIN account. Leave existing users alone."""
    try:
        data = UserCreate(full_name=full_name, email=email, password=password)
    except ValidationError as exc:
        raise ValueError(_validation_message(exc)) from None

    normalized_email = str(data.email).strip().lower()
    if auth_service.get_user_by_email(db, normalized_email) is not None:
        raise ValueError(DUPLICATE_EMAIL_MESSAGE)

    user = User(
        full_name=data.full_name,
        email=normalized_email,
        hashed_password=hash_password(data.password),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ValueError(DUPLICATE_EMAIL_MESSAGE) from None
    db.refresh(user)
    return user


def _run_create_admin(args: argparse.Namespace) -> int:
    try:
        full_name = (
            args.full_name if args.full_name is not None else input("Admin full name: ")
        ).strip()
        email = (args.email if args.email is not None else input("Admin email: ")).strip()
        if not full_name:
            raise ValueError("Full name is required.")
        if not email:
            raise ValueError("Email is required.")

        password = getpass.getpass("Password: ")
        confirmation = getpass.getpass("Confirm password: ")
        if password != confirmation:
            raise ValueError("Passwords do not match.")

        db = SessionLocal()
        try:
            user = create_initial_admin(
                db, full_name=full_name, email=email, password=password
            )
        finally:
            db.close()
    except (ValueError, EOFError, KeyboardInterrupt) as exc:
        message = (
            "Cancelled."
            if isinstance(exc, (EOFError, KeyboardInterrupt))
            else str(exc)
        )
        print(f"Error: {message}", file=sys.stderr)
        return 1

    print(f"Created ADMIN account: {user.email} (id={user.id})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli",
        description="Stockwise administrative command-line tools.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_admin = subparsers.add_parser(
        "create-admin", help="Create the initial ADMIN account."
    )
    create_admin.add_argument("--full-name", help="Admin full name.")
    create_admin.add_argument("--email", help="Admin email address.")
    create_admin.set_defaults(handler=_run_create_admin)

    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
