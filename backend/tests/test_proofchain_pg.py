"""Slice 4 real PostgreSQL tests: projects, immutable evidence, SHA-256 integrity, and authz."""

import hashlib
import os
import re
import uuid
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

import app.core.models  # noqa: F401
from alembic import command
from app.core.config import get_settings
from app.core.db import get_db
from app.infra.storage import LocalPrivateStorage
from app.main import create_app
from app.modules.accounts.dependencies import get_email_sender
from app.modules.accounts.seed import DEMO_PASSWORD, seed_accounts
from app.modules.identity.router import get_storage
from app.modules.proofchain.models import EvidenceVersion, Skill

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://skillproof:change_me_dev_only@127.0.0.1:5432/skillproof_test",
)

MINIMAL_PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"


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


@pytest.mark.skipif(not _pg_available(), reason="PostgreSQL test DB unreachable.")
class TestProofChainPostgres:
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
        self.tmp_path = tmp_path
        self.storage = LocalPrivateStorage(tmp_path / "storage")
        self.email_spy = CapturingEmailSender()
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

    def _login(self, email: str, password: str = DEMO_PASSWORD) -> str:
        resp = self.client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert resp.status_code == 200, resp.text
        return resp.json()["csrf_token"]

    def _create_project(self, csrf: str, skill_ids: list[str]) -> str:
        resp = self.client.post(
            "/api/v1/projects",
            json={
                "title": "TaskFlow React Dashboard",
                "description": "Accessible task tracker with keyboard navigation.",
                "individual_contribution": "Built state layer, filters, and unit tests solo.",
                "skill_ids": skill_ids,
                "repo_url": "https://github.com/example/taskflow",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert resp.status_code == 201, resp.text
        return resp.json()["id"]

    def test_versioning_immutability_integrity_tamper_and_submit(self) -> None:
        skills = self.db.scalars(select(Skill)).all()
        assert len(skills) == 6
        skill_ids = [str(skills[0].id), str(skills[1].id)]

        maya_csrf = self._login("maya.patel@skillproof.example")
        project_id = self._create_project(maya_csrf, skill_ids)

        # Cannot submit without evidence
        empty_submit = self.client.post(
            f"/api/v1/projects/{project_id}/submit", headers={"X-CSRF-Token": maya_csrf}
        )
        assert empty_submit.status_code == 409
        assert empty_submit.json()["error"]["code"] == "EVIDENCE_REQUIRED"

        # Disallowed extension rejected
        bad_ext = self.client.post(
            f"/api/v1/projects/{project_id}/evidence",
            files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
            headers={"X-CSRF-Token": maya_csrf},
        )
        assert bad_ext.status_code == 415

        # Upload v1 (text report)
        v1_bytes = b"Initial architecture notes for TaskFlow."
        v1_resp = self.client.post(
            f"/api/v1/projects/{project_id}/evidence",
            files={"file": ("architecture.txt", v1_bytes, "text/plain")},
            data={"change_note": "Initial report"},
            headers={"X-CSRF-Token": maya_csrf},
        )
        assert v1_resp.status_code == 201, v1_resp.text
        v1 = v1_resp.json()
        assert v1["version_number"] == 1
        assert v1["sha256_hash"] == hashlib.sha256(v1_bytes).hexdigest()
        assert "does not prove authorship" in v1["hash_disclaimer"]
        assert "storage_key" not in v1

        # Upload v2 (PDF) -> sequential immutable version
        v2_resp = self.client.post(
            f"/api/v1/projects/{project_id}/evidence",
            files={"file": ("report_v2.pdf", MINIMAL_PDF, "application/pdf")},
            data={"change_note": "Added diagrams"},
            headers={"X-CSRF-Token": maya_csrf},
        )
        assert v2_resp.status_code == 201
        v2 = v2_resp.json()
        assert v2["version_number"] == 2
        assert v2["sha256_hash"] == hashlib.sha256(MINIMAL_PDF).hexdigest()

        # DB trigger enforces immutability on evidence_versions
        with pytest.raises(DBAPIError, match="append-only"):
            self.db.execute(
                text("UPDATE evidence_versions SET change_note = 'tampered' WHERE id = :id"),
                {"id": uuid.UUID(v1["id"])},
            )
            self.db.commit()
        self.db.rollback()

        with pytest.raises(DBAPIError, match="append-only"):
            self.db.execute(
                text("DELETE FROM evidence_versions WHERE id = :id"),
                {"id": uuid.UUID(v1["id"])},
            )
            self.db.commit()
        self.db.rollback()

        # Untampered integrity check passes
        ok_check = self.client.post(
            f"/api/v1/evidence/{v1['id']}/verify-integrity",
            headers={"X-CSRF-Token": maya_csrf},
        )
        assert ok_check.status_code == 200
        assert ok_check.json()["matches"] is True
        assert ok_check.json()["file_missing"] is False

        # Tamper stored bytes on disk -> integrity check detects mismatch
        ev_row = self.db.get(EvidenceVersion, uuid.UUID(v1["id"]))
        assert ev_row is not None
        disk_path = self.tmp_path / "storage" / ev_row.storage_key
        disk_path.write_bytes(b"TAMPERED BYTES ON DISK")

        tamper_check = self.client.post(
            f"/api/v1/evidence/{v1['id']}/verify-integrity",
            headers={"X-CSRF-Token": maya_csrf},
        )
        assert tamper_check.status_code == 200
        assert tamper_check.json()["matches"] is False
        assert tamper_check.json()["computed_sha256"] != ev_row.sha256_hash

        # Submit assigns mentor and locks further uploads/edits
        submit = self.client.post(
            f"/api/v1/projects/{project_id}/submit", headers={"X-CSRF-Token": maya_csrf}
        )
        assert submit.status_code == 200
        assert submit.json()["status"] == "submitted"
        assert submit.json()["assignment"] is not None
        assert submit.json()["assignment"]["mentor_display_name"] == "Mentor Priya"

        locked_upload = self.client.post(
            f"/api/v1/projects/{project_id}/evidence",
            files={"file": ("late.txt", b"too late", "text/plain")},
            headers={"X-CSRF-Token": maya_csrf},
        )
        assert locked_upload.status_code == 409
        assert locked_upload.json()["error"]["code"] == "PROJECT_LOCKED"

        # IDOR: another candidate (Arjun) cannot view, download, or verify Maya's project
        arjun_csrf = self._login("arjun.nair@skillproof.example")
        assert self.client.get(f"/api/v1/projects/{project_id}").status_code == 404
        assert self.client.get(f"/api/v1/evidence/{v2['id']}/download").status_code == 404
        assert (
            self.client.post(
                f"/api/v1/evidence/{v2['id']}/verify-integrity",
                headers={"X-CSRF-Token": arjun_csrf},
            ).status_code
            == 404
        )

        # Assigned mentor CAN view project & download v2 evidence
        self._login("mentor@skillproof.example")
        mentor_proj = self.client.get(f"/api/v1/projects/{project_id}")
        assert mentor_proj.status_code == 200
        mentor_dl = self.client.get(f"/api/v1/evidence/{v2['id']}/download")
        assert mentor_dl.status_code == 200
        assert mentor_dl.content == MINIMAL_PDF
        assert "attachment" in mentor_dl.headers["content-disposition"]
        assert mentor_dl.headers["x-content-type-options"] == "nosniff"
