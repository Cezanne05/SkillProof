"""Slice 3 real PostgreSQL tests: identity reviews, magic-byte validation, IDOR, 90-day purge."""

import hashlib
import os
import re
import uuid
from collections.abc import Generator
from datetime import timedelta
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker

import app.core.models  # noqa: F401
from alembic import command
from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import utc_now
from app.infra.file_validation import EVIDENCE_ALLOWED_EXTS, validate_upload_bytes
from app.infra.storage import LocalPrivateStorage
from app.main import create_app
from app.modules.accounts.dependencies import get_email_sender
from app.modules.accounts.seed import DEMO_PASSWORD, seed_accounts
from app.modules.audit.models import AuditLog
from app.modules.identity.models import IdentityReview
from app.modules.identity.router import get_storage
from app.modules.identity.service import purge_expired_identity_documents

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://skillproof:change_me_dev_only@127.0.0.1:5432/skillproof_test",
)

MINIMAL_PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
MINIMAL_PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"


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


def test_evidence_validation_helper_unit() -> None:
    ok = validate_upload_bytes(
        filename="../../weird name/report.txt",
        data=b"hello evidence",
        allowed_exts=EVIDENCE_ALLOWED_EXTS,
        max_bytes=20 * 1024 * 1024,
        label="evidence",
    )
    assert ok.original_filename == "report.txt"
    assert ok.mime_type == "text/plain"

    with pytest.raises(AppError) as exc_info:
        validate_upload_bytes(
            filename="fake.pdf",
            data=b"not actually a pdf file",
            allowed_exts=EVIDENCE_ALLOWED_EXTS,
            max_bytes=20 * 1024 * 1024,
            label="evidence",
        )
    assert exc_info.value.status_code == 415

    with pytest.raises(AppError) as exc_info2:
        validate_upload_bytes(
            filename="notes.txt",
            data=b"a" * (20 * 1024 * 1024 + 1),
            allowed_exts=EVIDENCE_ALLOWED_EXTS,
            max_bytes=20 * 1024 * 1024,
            label="evidence",
        )
    assert exc_info2.value.status_code == 413


@pytest.mark.skipif(not _pg_available(), reason="PostgreSQL test DB unreachable.")
class TestIdentityPostgres:
    @pytest.fixture(autouse=True)
    def setup_db(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> Generator[None, None, None]:
        backend_dir = Path(__file__).resolve().parent.parent
        alembic_cfg = Config(str(backend_dir / "alembic.ini"))
        alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
        monkeypatch.setenv("DATABASE_URL", TEST_DB_URL)
        monkeypatch.setenv("FRONTEND_ORIGIN", "https://testserver")
        monkeypatch.setenv("SESSION_COOKIE_SECURE", "true")
        monkeypatch.setenv("PRIVATE_STORAGE_ROOT", str(tmp_path / "storage"))
        get_settings.cache_clear()
        command.upgrade(alembic_cfg, "head")

        engine = create_engine(TEST_DB_URL, pool_pre_ping=True, future=True)
        with engine.begin() as conn:
            from tests.db_helpers import TRUNCATE_ALL_SQL

            conn.execute(text(TRUNCATE_ALL_SQL))
        factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
        self.db: Session = factory()
        self.email_spy = CapturingEmailSender()
        self.storage = LocalPrivateStorage(tmp_path / "storage")
        seed_accounts(self.db)

        app = create_app()
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_email_sender] = lambda: self.email_spy
        app.dependency_overrides[get_storage] = lambda: self.storage
        self.client = TestClient(app, base_url="https://testserver")
        try:
            yield
        finally:
            self.client.close()
            self.db.close()
            engine.dispose()
            get_settings.cache_clear()

    def _register_candidate(self, email: str, *, verify_email: bool = True) -> str:
        resp = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "StrongPassword123!",
                "full_name": "Synthetic Identity User",
                "display_name": "Synth I.",
                "role": "candidate",
                "age_confirmed_18_plus": True,
            },
        )
        assert resp.status_code == 201
        if verify_email:
            token = self.email_spy.last_token_for(email)
            verify = self.client.post("/api/v1/auth/verify-email", json={"token": token})
            assert verify.status_code == 200
        return self._login(email, "StrongPassword123!")

    def _login(self, email: str, password: str) -> str:
        resp = self.client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert resp.status_code == 200, resp.text
        return resp.json()["csrf_token"]

    def test_college_email_flow_keeps_manual_review_and_separate_statuses(self) -> None:
        csrf = self._register_candidate("student1@skillproof.example")

        # Non-college email domain rejected
        bad = self.client.post(
            "/api/v1/identity/college-email",
            json={"college_email": "student1@gmail.com"},
            headers={"X-CSRF-Token": csrf},
        )
        assert bad.status_code == 422
        assert bad.json()["error"]["code"] == "NON_COLLEGE_EMAIL_DOMAIN"

        # Valid college domain creates pending review
        submit = self.client.post(
            "/api/v1/identity/college-email",
            json={"college_email": "student1@nit.ac.in"},
            headers={"X-CSRF-Token": csrf},
        )
        assert submit.status_code == 201
        review_id = submit.json()["id"]
        assert submit.json()["status"] == "pending"

        # Duplicate pending submission blocked
        dup = self.client.post(
            "/api/v1/identity/college-email",
            json={"college_email": "student1@nit.ac.in"},
            headers={"X-CSRF-Token": csrf},
        )
        assert dup.status_code == 409

        # Admin cannot approve before college email ownership is confirmed
        admin_csrf = self._login("admin@skillproof.example", DEMO_PASSWORD)
        early = self.client.post(
            f"/api/v1/admin/identity-reviews/{review_id}/decide",
            json={"decision": "approved"},
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert early.status_code == 409
        assert early.json()["error"]["code"] == "COLLEGE_EMAIL_NOT_CONFIRMED"

        # Confirming college email still leaves status 'pending'
        token = self.email_spy.last_token_for("student1@nit.ac.in")
        confirm = self.client.post("/api/v1/identity/college-email/confirm", json={"token": token})
        assert confirm.status_code == 200
        assert confirm.json()["status"] == "pending"
        assert confirm.json()["college_email_confirmed_at"] is not None

        # Reusing single-use token fails
        reuse = self.client.post("/api/v1/identity/college-email/confirm", json={"token": token})
        assert reuse.status_code == 400

        # Admin approves manually
        approve = self.client.post(
            f"/api/v1/admin/identity-reviews/{review_id}/decide",
            json={"decision": "approved", "decision_notes": "Verified domain & confirmation"},
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert approve.status_code == 200
        assert approve.json()["status"] == "approved"

        # Candidate sees email_verified=True, identity='approved', verified_skills_count=0
        self._login("student1@skillproof.example", "StrongPassword123!")
        me = self.client.get("/api/v1/auth/me").json()
        assert me["statuses"]["email_verified"] is True
        assert me["statuses"]["identity_review_status"] == "approved"
        assert me["statuses"]["verified_skills_count"] == 0

    def test_document_upload_validation_idor_and_90_day_purge(self) -> None:
        csrf_a = self._register_candidate("doc.a@skillproof.example")

        # Disguised text file renamed to .pdf rejected by magic-byte check
        bad_magic = self.client.post(
            "/api/v1/identity/document",
            files={"file": ("id_card.pdf", b"plain text pretending to be pdf", "application/pdf")},
            headers={"X-CSRF-Token": csrf_a},
        )
        assert bad_magic.status_code == 415
        assert bad_magic.json()["error"]["code"] == "INVALID_FILE_CONTENT"

        # Oversized (> 10 MB) rejected with 413
        too_big = self.client.post(
            "/api/v1/identity/document",
            files={"file": ("big.pdf", MINIMAL_PDF + b"0" * (10 * 1024 * 1024), "application/pdf")},
            headers={"X-CSRF-Token": csrf_a},
        )
        assert too_big.status_code == 413

        # Valid PDF succeeds
        ok_upload = self.client.post(
            "/api/v1/identity/document",
            files={"file": ("campus_id.pdf", MINIMAL_PDF, "application/pdf")},
            headers={"X-CSRF-Token": csrf_a},
        )
        assert ok_upload.status_code == 201
        review_id = ok_upload.json()["id"]
        assert ok_upload.json()["document_sha256"] == hashlib.sha256(MINIMAL_PDF).hexdigest()
        assert "document_storage_key" not in ok_upload.json()

        # Owner can download with attachment + nosniff
        owner_dl = self.client.get(f"/api/v1/identity/reviews/{review_id}/document")
        assert owner_dl.status_code == 200
        assert owner_dl.content == MINIMAL_PDF
        assert "attachment" in owner_dl.headers["content-disposition"]
        assert owner_dl.headers["x-content-type-options"] == "nosniff"

        # Candidate A denied admin endpoints
        assert self.client.get("/api/v1/admin/identity-reviews").status_code == 403

        # Candidate B cannot download Candidate A's private identity doc (IDOR blocked)
        self._register_candidate("doc.b@skillproof.example")
        idor_dl = self.client.get(f"/api/v1/identity/reviews/{review_id}/document")
        assert idor_dl.status_code == 404

        # Admin can download, reject (so Candidate A can resubmit PNG), and approve
        admin_csrf = self._login("admin@skillproof.example", DEMO_PASSWORD)
        admin_dl = self.client.get(f"/api/v1/identity/reviews/{review_id}/document")
        assert admin_dl.status_code == 200
        assert admin_dl.content == MINIMAL_PDF

        rej = self.client.post(
            f"/api/v1/admin/identity-reviews/{review_id}/decide",
            json={"decision": "rejected", "decision_notes": "Blurry scan"},
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert rej.status_code == 200

        # Simulate decision aged 91 days -> dry run counts 1, execute purges file & audits
        review_row = self.db.get(IdentityReview, uuid.UUID(review_id))
        assert review_row is not None
        storage_key = review_row.document_storage_key
        assert storage_key is not None
        review_row.decided_at = utc_now() - timedelta(days=91)
        self.db.commit()

        dry = purge_expired_identity_documents(self.db, storage=self.storage, dry_run=True)
        assert dry.eligible_count == 1
        assert dry.purged_count == 0
        assert self.storage.read_bytes(storage_key) == MINIMAL_PDF

        executed = purge_expired_identity_documents(self.db, storage=self.storage, dry_run=False)
        assert executed.purged_count == 1
        self.db.refresh(review_row)
        assert review_row.document_storage_key is None
        assert review_row.document_deleted_at is not None
        assert review_row.status == "rejected"  # Decision record preserved!

        with pytest.raises(FileNotFoundError):
            self.storage.read_bytes(storage_key)

        # Downloading purged doc returns 410 Gone
        assert self.client.get(f"/api/v1/identity/reviews/{review_id}/document").status_code == 410

        audit_actions = set(self.db.scalars(select(AuditLog.action)).all())
        assert "identity_review.document_purged" in audit_actions

        # Candidate A can resubmit a valid PNG after rejection
        csrf_a = self._login("doc.a@skillproof.example", "StrongPassword123!")
        resub = self.client.post(
            "/api/v1/identity/document",
            files={"file": ("campus_id.png", MINIMAL_PNG, "image/png")},
            headers={"X-CSRF-Token": csrf_a},
        )
        assert resub.status_code == 201
        assert resub.json()["status"] == "pending"

    def test_unverified_email_cannot_submit_identity_review(self) -> None:
        # Note: approving an identity review later does NOT mark email_verified=True.
        csrf = self._register_candidate("unver@skillproof.example", verify_email=False)
        resp = self.client.post(
            "/api/v1/identity/college-email",
            json={"college_email": "unver@stateuniv.edu"},
            headers={"X-CSRF-Token": csrf},
        )
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == "EMAIL_NOT_VERIFIED"
