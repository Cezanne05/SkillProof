"""PostgreSQL-backed atomic fixed-window rate limiter (no Redis required)."""

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import sha256_hex, utc_now


@dataclass(frozen=True)
class RateLimitRule:
    name: str
    max_hits: int
    window_seconds: int


AUTH_REGISTER_LIMIT = RateLimitRule("auth_register", max_hits=5, window_seconds=15 * 60)
AUTH_LOGIN_LIMIT = RateLimitRule("auth_login", max_hits=10, window_seconds=15 * 60)
AUTH_RESEND_VERIFY_LIMIT = RateLimitRule("auth_resend_verify", max_hits=3, window_seconds=15 * 60)
AUTH_FORGOT_PASSWORD_LIMIT = RateLimitRule(
    "auth_forgot_password", max_hits=5, window_seconds=15 * 60
)
AUTH_RESET_PASSWORD_LIMIT = RateLimitRule(
    "auth_reset_password", max_hits=10, window_seconds=15 * 60
)


def build_bucket_key(rule: RateLimitRule, ip_address: str, email: str | None = None) -> str:
    ip_norm = (ip_address or "unknown").strip()
    if email:
        email_hash = sha256_hex(email.strip().lower())[:16]
        return f"{rule.name}:{ip_norm}:{email_hash}"
    return f"{rule.name}:{ip_norm}"


def enforce_rate_limit(
    db: Session,
    *,
    rule: RateLimitRule,
    ip_address: str,
    email: str | None = None,
    now: datetime | None = None,
) -> None:
    current_time = now or utc_now()
    cutoff = current_time - timedelta(seconds=rule.window_seconds)
    bucket_key = build_bucket_key(rule, ip_address, email)

    row = db.execute(
        text(
            """
            INSERT INTO rate_limit_buckets (bucket_key, window_start, hit_count, updated_at)
            VALUES (:key, :now, 1, :now)
            ON CONFLICT (bucket_key) DO UPDATE
            SET hit_count = CASE
                    WHEN rate_limit_buckets.window_start <= :cutoff THEN 1
                    ELSE rate_limit_buckets.hit_count + 1
                END,
                window_start = CASE
                    WHEN rate_limit_buckets.window_start <= :cutoff THEN :now
                    ELSE rate_limit_buckets.window_start
                END,
                updated_at = :now
            RETURNING hit_count, window_start
            """
        ),
        {"key": bucket_key, "now": current_time, "cutoff": cutoff},
    ).one()
    db.commit()

    hit_count = int(row.hit_count)
    if hit_count > rule.max_hits:
        elapsed = (current_time - row.window_start).total_seconds()
        retry_after = max(1, math.ceil(rule.window_seconds - elapsed))
        raise AppError(
            status_code=429,
            code="RATE_LIMITED",
            message="Too many requests. Please wait and try again.",
            details={"retry_after_seconds": retry_after},
        )
