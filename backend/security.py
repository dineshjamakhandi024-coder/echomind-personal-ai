"""Argon2 password hashing and cryptographic session cookie authentication."""

from typing import Any
import hashlib
import hmac
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException, Request, Response, status

from . import config, database

_ph = PasswordHasher()


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password_hash: str, plain_password: str) -> bool:
    try:
        return _ph.verify(password_hash, plain_password)
    except (VerifyMismatchError, Exception):
        return False


def generate_raw_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    return hmac.new(
        config.SESSION_SECRET.encode("utf-8"),
        raw_token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def set_session_cookie(response: Response, raw_token: str, ttl_sec: int, remember_me: bool) -> None:
    response.set_cookie(
        key=config.SESSION_COOKIE_NAME,
        value=raw_token,
        max_age=ttl_sec if remember_me else None,
        httponly=True,
        samesite="lax",
        secure=config.COOKIE_SECURE,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=config.SESSION_COOKIE_NAME, path="/")


def resolve_user_from_request(request: Request) -> dict[str, Any] | None:
    raw_token = request.cookies.get(config.SESSION_COOKIE_NAME)
    if not raw_token:
        return None
    token_digest = hash_token(raw_token)
    with database.get_db() as conn:
        return database.get_user_for_session(
            conn,
            token_digest,
            idle_timeout_sec=config.SESSION_IDLE_TIMEOUT_SEC,
        )


def require_authenticated_user(request: Request) -> dict[str, Any]:
    user = resolve_user_from_request(request)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    return user
