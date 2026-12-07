"""Authentication, case-level authorisation and CSRF helpers."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from .models import ClaimCase, User


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Password must be at least 12 characters")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return f"pbkdf2_sha256$310000${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, rounds, salt_hex, digest_hex = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(rounds))
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def csrf_token(request: Request) -> str:
    token = request.session.get("csrf")
    if not token:
        token = secrets.token_urlsafe(32)
        request.session["csrf"] = token
    return token


def require_user(request: Request, db: Session) -> User:
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=303, headers={"Location": "/login"})
    user = db.get(User, user_id)
    if user is None or not user.active:
        request.session.clear()
        raise HTTPException(status_code=303, headers={"Location": "/login"})
    return user


def get_case_for_user(db: Session, case_id: str, user: User) -> ClaimCase:
    case = db.get(ClaimCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Claim case not found")
    if user.role not in {"reviewer", "admin"} and case.owner_id != user.id:
        # Return 404 instead of revealing that another person's case exists.
        raise HTTPException(status_code=404, detail="Claim case not found")
    return case


def require_reviewer(user: User) -> None:
    if user.role not in {"reviewer", "admin"}:
        raise HTTPException(status_code=403, detail="Reviewer access required")
