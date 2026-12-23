"""Slice 2 real PostgreSQL integration tests: auth, sessions, CSRF, RBAC, rate limits, wallet."""

import os
import re
import uuid
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, sessionmaker

import app.core.models  # noqa: F401
from alembic import command
from app.core.config import get_settings
from app.core.db import get_db
from app.main import create_app
from app.modules.accounts.dependencies import get_email_sender
from app.modules.accounts.models import User
from app.modules.accounts.seed import DEMO_PASSWORD, seed_accounts
from app.modules.audit.models import AuditLog
from app.modules.skillbarter.models import LedgerTransaction, Wallet

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://skillproof:change_me_dev_only@127.0.0.1:5432/skillproof_test",
)


class CapturingEmailSender:
    def __init__(self) -> None:
        self.sent: list[dict[str, str]] = []

    def send(self, *, to_email: str, subject: str, body: str) -> None:
        self.sent.append({"to_email": to_email, "subject": subject, "body": body})

    def last_token_for(self, email: str) -> str:
        for msg in reversed(self.sent):
            if msg["to_email"] == email:
                match = re.search(r"token=([A-Za-z0-9_\-]+)", msg["body"])
                if match:
                    return match.group(1)
        raise AssertionError(f"No token email captured for {email}")


def _pg_available() -> bool:
    try:
        engine = create_engine(TEST_DB_URL, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        engine.dispose()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _pg_available(),
    reason=f"PostgreSQL test DB unreachable at {TEST_DB_URL}. Start Docker Compose postgres first.",
)


@pytest.fixture(scope="module")
def pg_engine():
    backend_dir = Path(__file__).resolve().parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    prev_db = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = TEST_DB_URL
    get_settings.cache_clear()
    try:
        command.upgrade(alembic_cfg, "head")
    finally:
        if prev_db is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = prev_db
        get_settings.cache_clear()

    engine = create_engine(TEST_DB_URL, pool_pre_ping=True, future=True)
    yield engine
    engine.dispose()


@pytest.fixture
def pg_session(pg_engine) -> Generator[Session, None, None]:
    # Truncate mutable tables safely while keeping roles table seeded by migration.
    with pg_engine.begin() as conn:
        from tests.db_helpers import TRUNCATE_ALL_SQL

        conn.execute(text(TRUNCATE_ALL_SQL))
    factory = sessionmaker(bind=pg_engine, autoflush=False, autocommit=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def email_spy() -> CapturingEmailSender:
    return CapturingEmailSender()


@pytest.fixture
def api_client(
    pg_session: Session,
    email_spy: CapturingEmailSender,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", TEST_DB_URL)
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://testserver")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "true")
    monkeypatch.setenv("PRIVATE_STORAGE_ROOT", str(tmp_path / "storage"))
    monkeypatch.setenv("OLLAMA_ENABLED", "false")
    get_settings.cache_clear()

    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        yield pg_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_email_sender] = lambda: email_spy

    with TestClient(app, base_url="https://testserver") as client:
        yield client

    app.dependency_overrides.clear()
    get_settings.cache_clear()


def _register_and_verify(
    api_client: TestClient,
    email_spy: CapturingEmailSender,
    *,
    email: str,
    role: str = "candidate",
    password: str = "StrongPass123!",
) -> dict:
    resp = api_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": "Synthetic Tester",
            "display_name": "Synth T.",
            "role": role,
            "age_confirmed_18_plus": True,
        },
    )
    assert resp.status_code == 201, resp.text
    token = email_spy.last_token_for(email)
    verify_resp = api_client.post("/api/v1/auth/verify-email", json={"token": token})
    assert verify_resp.status_code == 200
    # Reusing the same single-use verification token must fail
    reuse_resp = api_client.post("/api/v1/auth/verify-email", json={"token": token})
    assert reuse_resp.status_code == 400
    return resp.json()


def test_register_requires_18_plus_and_prevents_duplicates(
    api_client: TestClient, email_spy: CapturingEmailSender
) -> None:
    bad = api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "young@skillproof.example",
            "password": "StrongPass123!",
            "full_name": "Young User",
            "display_name": "Young U.",
            "role": "candidate",
            "age_confirmed_18_plus": False,
        },
    )
    assert bad.status_code == 422

    first = api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "one@skillproof.example",
            "password": "StrongPass123!",
            "full_name": "First User",
            "display_name": "First U.",
            "role": "candidate",
            "age_confirmed_18_plus": True,
        },
    )
    assert first.status_code == 201
    user = first.json()["user"]
    # Three strictly separate statuses
    assert user["statuses"]["email_verified"] is False
    assert user["statuses"]["identity_review_status"] == "not_submitted"
    assert user["statuses"]["verified_skills_count"] == 0
    assert user["wallet"]["balance_minutes"] == 120
    assert email_spy.last_token_for("one@skillproof.example")

    dup = api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "ONE@skillproof.example",
            "password": "StrongPass123!",
            "full_name": "Dup User",
            "display_name": "Dup U.",
            "role": "candidate",
            "age_confirmed_18_plus": True,
        },
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"


def test_login_cookie_flags_csrf_profile_logout_and_ledger(
    api_client: TestClient, email_spy: CapturingEmailSender, pg_session: Session
) -> None:
    _register_and_verify(api_client, email_spy, email="maya@skillproof.example")

    bad_pw = api_client.post(
        "/api/v1/auth/login",
        json={"email": "maya@skillproof.example", "password": "WrongPassword!"},
    )
    unknown = api_client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@skillproof.example", "password": "WrongPassword!"},
    )
    assert bad_pw.status_code == 401
    assert unknown.status_code == 401
    assert bad_pw.json()["error"]["message"] == unknown.json()["error"]["message"]

    login_resp = api_client.post(
        "/api/v1/auth/login",
        json={"email": "maya@skillproof.example", "password": "StrongPass123!"},
    )
    assert login_resp.status_code == 200
    set_cookie = login_resp.headers["set-cookie"].lower()
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    assert "secure" in set_cookie

    csrf = login_resp.json()["csrf_token"]
    assert csrf

    # Missing CSRF token rejected
    no_csrf = api_client.patch("/api/v1/profile", json={"headline": "Blocked"})
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "CSRF_TOKEN_MISSING"

    # Bad CSRF token rejected
    bad_csrf = api_client.patch(
        "/api/v1/profile",
        json={"headline": "Blocked"},
        headers={"X-CSRF-Token": "wrong-token"},
    )
    assert bad_csrf.status_code == 403
    assert bad_csrf.json()["error"]["code"] == "CSRF_TOKEN_INVALID"

    # Cross-origin rejected even with valid CSRF token
    cross_origin = api_client.patch(
        "/api/v1/profile",
        json={"headline": "Blocked"},
        headers={"X-CSRF-Token": csrf, "Origin": "https://evil.example"},
    )
    assert cross_origin.status_code == 403
    assert cross_origin.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"

    # Valid CSRF succeeds
    ok_patch = api_client.patch(
        "/api/v1/profile",
        json={"headline": "Full-stack candidate", "display_name": "Maya P."},
        headers={"X-CSRF-Token": csrf, "Origin": "https://testserver"},
    )
    assert ok_patch.status_code == 200
    assert ok_patch.json()["headline"] == "Full-stack candidate"

    # Wallet reconciles with ledger sum
    wallet_resp = api_client.get("/api/v1/wallet")
    assert wallet_resp.status_code == 200
    assert wallet_resp.json()["balance_minutes"] == 120
    assert wallet_resp.json()["available_minutes"] == 120

    ledger_resp = api_client.get("/api/v1/wallet/ledger")
    assert ledger_resp.status_code == 200
    assert ledger_resp.json()["total"] == 1
    assert ledger_resp.json()["items"][0]["tx_type"] == "signup_grant"

    # Candidate denied recruiter endpoint
    assert api_client.get("/api/v1/recruiter/status").status_code == 403

    # Verify DB ledger sum matches wallet balance
    wallet_row = pg_session.scalar(select(Wallet))
    assert wallet_row is not None
    ledger_sum = pg_session.scalar(
        select(func.coalesce(func.sum(LedgerTransaction.delta_minutes), 0)).where(
            LedgerTransaction.wallet_id == wallet_row.id
        )
    )
    assert int(ledger_sum or 0) == wallet_row.balance_minutes == 120

    # Logout revokes session
    logout_resp = api_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert logout_resp.status_code == 200
    assert api_client.get("/api/v1/auth/me").status_code == 401


def test_password_reset_revokes_all_sessions(
    api_client: TestClient, email_spy: CapturingEmailSender
) -> None:
    _register_and_verify(api_client, email_spy, email="reset@skillproof.example")
    login_resp = api_client.post(
        "/api/v1/auth/login",
        json={"email": "reset@skillproof.example", "password": "StrongPass123!"},
    )
    assert login_resp.status_code == 200
    assert api_client.get("/api/v1/auth/me").status_code == 200

    forgot = api_client.post(
        "/api/v1/auth/forgot-password", json={"email": "reset@skillproof.example"}
    )
    assert forgot.status_code == 200
    reset_token = email_spy.last_token_for("reset@skillproof.example")

    reset = api_client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "BrandNewPassword456!"},
    )
    assert reset.status_code == 200

    # Existing cookie must now be rejected
    assert api_client.get("/api/v1/auth/me").status_code == 401

    old_login = api_client.post(
        "/api/v1/auth/login",
        json={"email": "reset@skillproof.example", "password": "StrongPass123!"},
    )
    assert old_login.status_code == 401
    new_login = api_client.post(
        "/api/v1/auth/login",
        json={"email": "reset@skillproof.example", "password": "BrandNewPassword456!"},
    )
    assert new_login.status_code == 200


def test_login_rate_limiting_triggers_429(api_client: TestClient) -> None:
    for _ in range(10):
        resp = api_client.post(
            "/api/v1/auth/login",
            json={"email": "spam@skillproof.example", "password": "WrongPassword!"},
        )
        assert resp.status_code == 401
    blocked = api_client.post(
        "/api/v1/auth/login",
        json={"email": "spam@skillproof.example", "password": "WrongPassword!"},
    )
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMITED"
    assert blocked.json()["error"]["details"]["retry_after_seconds"] >= 1


def test_seed_idempotent_and_recruiter_approval_gate(
    api_client: TestClient, pg_session: Session
) -> None:
    first = seed_accounts(pg_session)
    assert first == {"created": 7, "skipped": 0}
    second = seed_accounts(pg_session)
    assert second == {"created": 0, "skipped": 7}

    # Pending recruiter is blocked until approved
    pending_login = api_client.post(
        "/api/v1/auth/login",
        json={"email": "pending.recruiter@skillproof.example", "password": DEMO_PASSWORD},
    )
    assert pending_login.status_code == 200
    assert pending_login.json()["recruiter_approval_status"] == "pending"
    assert pending_login.json()["wallet"] is None
    blocked = api_client.get("/api/v1/recruiter/status")
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "RECRUITER_APPROVAL_PENDING"

    # Approved recruiter passes gate
    approved_login = api_client.post(
        "/api/v1/auth/login",
        json={"email": "recruiter@skillproof.example", "password": DEMO_PASSWORD},
    )
    assert approved_login.status_code == 200
    ok = api_client.get("/api/v1/recruiter/status")
    assert ok.status_code == 200
    assert ok.json()["can_publish_jobs"] is True


def test_database_immutability_triggers_and_check_constraints(
    pg_session: Session,
) -> None:
    seed_accounts(pg_session)
    tx = pg_session.scalar(select(LedgerTransaction))
    audit = pg_session.scalar(select(AuditLog))
    wallet = pg_session.scalar(select(Wallet))
    assert tx is not None and audit is not None and wallet is not None

    with pytest.raises(DBAPIError, match="append-only"):
        pg_session.execute(
            text("UPDATE ledger_transactions SET delta_minutes = 999 WHERE id = :id"),
            {"id": tx.id},
        )
        pg_session.commit()
    pg_session.rollback()

    with pytest.raises(DBAPIError, match="append-only"):
        pg_session.execute(text("DELETE FROM ledger_transactions WHERE id = :id"), {"id": tx.id})
        pg_session.commit()
    pg_session.rollback()

    with pytest.raises(DBAPIError, match="append-only"):
        pg_session.execute(
            text("UPDATE audit_logs SET action = 'tampered' WHERE id = :id"), {"id": audit.id}
        )
        pg_session.commit()
    pg_session.rollback()

    with pytest.raises(IntegrityError):
        pg_session.execute(
            text("UPDATE wallets SET balance_minutes = -1 WHERE id = :id"), {"id": wallet.id}
        )
        pg_session.commit()
    pg_session.rollback()

    with pytest.raises(IntegrityError):
        pg_session.add(
            User(
                id=uuid.uuid4(),
                email="minor@skillproof.example",
                password_hash="argon2-placeholder",
                full_name="Minor User",
                display_name="Minor",
                age_confirmed_18_plus=False,
            )
        )
        pg_session.commit()
    pg_session.rollback()
