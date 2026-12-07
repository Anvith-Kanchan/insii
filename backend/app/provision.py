"""Trusted-operator commands for provisioning reviewer accounts.

Run from backend/ on a controlled host shell. There is intentionally no public
HTTP endpoint to grant reviewer or admin privileges.
"""
from __future__ import annotations

import argparse
from getpass import getpass

from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import User
from .security import hash_password


def create_reviewer(db: Session, email: str, display_name: str, password: str) -> User:
    email = email.strip().lower()
    display_name = display_name.strip()
    if not email or "@" not in email or len(email) > 255:
        raise ValueError("A valid email address is required")
    if not (2 <= len(display_name) <= 120):
        raise ValueError("Reviewer name must contain between 2 and 120 characters")
    if db.query(User).filter(User.email == email).first():
        raise ValueError("An account with that email already exists; no role was changed")
    user = User(email=email, display_name=display_name,
                password_hash=hash_password(password), role="reviewer", active=True)
    db.add(user)
    db.commit()
    return user


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision an Insii claims reviewer")
    sub = parser.add_subparsers(dest="command", required=True)
    reviewer = sub.add_parser("reviewer", help="Create a reviewer account")
    reviewer.add_argument("--email", required=True)
    reviewer.add_argument("--name", required=True)
    args = parser.parse_args()

    password = getpass("New reviewer password (12+ characters): ")
    confirmation = getpass("Confirm password: ")
    if password != confirmation:
        parser.error("Password confirmation did not match")
    try:
        with SessionLocal() as db:
            user = create_reviewer(db, args.email, args.name, password)
        print(f"Created reviewer account {user.email} ({user.id}).")
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
