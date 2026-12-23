"""Security helpers: Argon2id password hashing, opaque tokens, and session-bound CSRF."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_ph = PasswordHasher()  # Uses Argon2id by default with OWASP-recommended parameters.
_DUMMY_HASH = _ph.hash("skillproof-timing-equalization-placeholder")
_CSRF_CONTEXT = b"skillproof-csrf-v1"


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def burn_password_check(password: str) -> None:
    """Equalize response timing when verifying an unknown email."""
    verify_password(password, _DUMMY_HASH)


def generate_opaque_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def derive_csrf_token(raw_session_token: str) -> str:
    """Derive a session-bound CSRF token without storing plaintext CSRF state in DB."""
    return hmac.new(raw_session_token.encode("utf-8"), _CSRF_CONTEXT, hashlib.sha256).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def utc_now() -> datetime:
    return datetime.now(UTC)


def expires_in(*, hours: int = 0, minutes: int = 0) -> datetime:
    return utc_now() + timedelta(hours=hours, minutes=minutes)
