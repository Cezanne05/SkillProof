"""Phase 3 tests: matching formula, gaps, duplicate apps, evidence sharing, SkillBarter concurrency, disputes."""

import concurrent.futures
import os
import uuid
from collections.abc import Generator
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker

import app.core.models  # noqa: F401
from alembic import command
from app.cli import main as cli_main
from app.core.config import get_settings
from app.core.db import get_db
from app.infra.storage import LocalPrivateStorage
from app.main import create_app
from app.modules.accounts.models import User
from app.modules.accounts.seed import DEMO_PASSWORD, seed_accounts
from app.modules.assessments.models import CandidateSkill
from app.modules.identity.router import get_storage
from app.modules.jobs.matching import (
    CandidateSkillInput,
    SkillRequirementInput,
    compute_match_and_gaps,
)
from app.modules.jobs.models import Job
from app.modules.proofchain.models import Skill
from app.modules.skillbarter.models import LedgerTransaction, Wallet
from tests.db_helpers import TRUNCATE_ALL_SQL

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://skillproof:change_me_dev_only@127.0.0.1:5432/skillproof_test",
)


def _pg_available() -> bool:
    try:
        engine = create_engine(TEST_DB_URL, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        engine.dispose()
        return True
    except Exception:
        return False


def test_matching_formula_and_unverified_labels() -> None:
    reqs = [
        SkillRequirementInput("1", "react", "React", Decimal("75"), Decimal("3")),
        SkillRequirementInput("2", "sql", "SQL", Decimal("70"), Decimal("3")),
        SkillRequirementInput("3", "rest-apis", "REST APIs", Decimal("70"), Decimal("2")),
    ]
    cand = {
        "1": CandidateSkillInput(Decimal("85"), Decimal("85"), "verified"),
        "2": CandidateSkillInput(Decimal("45"), Decimal("70"), "verified"),
    }
    res = compute_match_and_gaps(reqs, cand)
    assert res.match_pct == 61.61
    by_slug = {r.skill_slug: r for r in res.rows}
    assert by_slug["react"].action == "meets"
    assert by_slug["sql"].action == "find_educator"
    assert by_slug["rest-apis"].match_label == "Unverified"
    assert by_slug["rest-apis"].match_label != "Failed"
    assert by_slug["rest-apis"].action == "complete_assessment"


@pytest.mark.skipif(not _pg_available(), reason="PostgreSQL test DB unreachable.")
class TestPhase3Postgres:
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
        monkeypatch.setenv(
            "CREDENTIAL_SIGNING_PRIVATE_KEY_PATH", str(tmp_path / "keys" / "priv.pem")
        )
        monkeypatch.setenv(
            "CREDENTIAL_SIGNING_PUBLIC_KEY_PATH", str(tmp_path / "keys" / "pub.pem")
        )
        get_settings.cache_clear()
        cli_main(["generate-signing-keys"])
        command.upgrade(alembic_cfg, "head")

        self.engine = create_engine(TEST_DB_URL, pool_size=12, max_overflow=12, pool_pre_ping=True)
        with self.engine.begin() as conn:
            conn.execute(text(TRUNCATE_ALL_SQL))
        self.factory = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.db: Session = self.factory()
        self.storage = LocalPrivateStorage(tmp_path / "storage")
        seed_accounts(self.db)

        app = create_app()

        def _session_per_request() -> Generator[Session, None, None]:
            s = self.factory()
            try:
                yield s
            finally:
                s.close()

        app.dependency_overrides[get_db] = _session_per_request
        app.dependency_overrides[get_storage] = lambda: self.storage
        self.app = app
        self.client = TestClient(app, base_url="https://testserver")
        try:
            yield
        finally:
            self.client.close()
            self.db.close()
            self.engine.dispose()
            get_settings.cache_clear()

    def _login(self, client: TestClient, email: str, password: str = DEMO_PASSWORD) -> str:
        resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert resp.status_code == 200, resp.text
        return resp.json()["csrf_token"]

    def test_gap_report_apply_duplicate_and_recruiter_evidence_isolation(self) -> None:
        job = self.db.scalar(select(Job).where(Job.title == "Junior Full-Stack Engineer"))
        assert job is not None
        react = self.db.scalar(select(Skill).where(Skill.slug == "react"))
        assert react is not None

        # Maya uploads 2 evidence files; she shares ONLY v1 when applying with gaps!
        maya_csrf = self._login(self.client, "maya.patel@skillproof.example")
        gap = self.client.get(f"/api/v1/jobs/{job.id}/gap-report").json()
        assert gap["advisory_only"] is True
        assert gap["auto_reject"] is False
        assert gap["match_pct"] == 61.61

        proj = self.client.post(
            "/api/v1/projects",
            json={
                "title": "Maya Portfolio App",
                "description": "React accessible dashboard with tests.",
                "individual_contribution": "Designed and built entire frontend.",
                "skill_ids": [str(react.id)],
            },
            headers={"X-CSRF-Token": maya_csrf},
        ).json()
        v1 = self.client.post(
            f"/api/v1/projects/{proj['id']}/evidence",
            files={"file": ("shared_v1.txt", b"Shared evidence content", "text/plain")},
            headers={"X-CSRF-Token": maya_csrf},
        ).json()
        v2 = self.client.post(
            f"/api/v1/projects/{proj['id']}/evidence",
            files={"file": ("private_v2.txt", b"Unshared evidence content", "text/plain")},
            headers={"X-CSRF-Token": maya_csrf},
        ).json()

        # Apply even though SQL is 45/70 and REST APIs is unverified!
        app_resp = self.client.post(
            f"/api/v1/jobs/{job.id}/applications",
            json={
                "cover_note": "Eager to grow in SQL and REST APIs.",
                "shared_evidence_version_ids": [v1["id"]],
                "shared_credential_ids": [],
            },
            headers={"X-CSRF-Token": maya_csrf},
        )
        assert app_resp.status_code == 201, app_resp.text

        # Duplicate application blocked (409)
        dup = self.client.post(
            f"/api/v1/jobs/{job.id}/applications",
            json={"cover_note": "Second try"},
            headers={"X-CSRF-Token": maya_csrf},
        )
        assert dup.status_code == 409
        assert dup.json()["error"]["code"] == "DUPLICATE_APPLICATION"

        # Approved owning recruiter sees applicant + ONLY shared v1, NOT unshared v2!
        rec_csrf = self._login(self.client, "recruiter@skillproof.example")
        applicants = self.client.get(f"/api/v1/recruiter/jobs/{job.id}/applicants").json()
        assert len(applicants) == 1
        assert [e["id"] for e in applicants[0]["shared_evidence"]] == [v1["id"]]
        assert self.client.get(f"/api/v1/evidence/{v1['id']}/download").status_code == 200
        assert self.client.get(f"/api/v1/evidence/{v2['id']}/download").status_code == 404

        # Manual recruiter status update works
        upd = self.client.patch(
            f"/api/v1/recruiter/applications/{applicants[0]['application_id']}/status",
            json={"status": "shortlisted", "recruiter_notes": "Strong React proof"},
            headers={"X-CSRF-Token": rec_csrf},
        )
        assert upd.status_code == 200

        # Another recruiter cannot access Jordan's job/applicants or shared evidence
        admin_csrf = self._login(self.client, "admin@skillproof.example")
        pending = self.db.scalar(
            select(User).where(User.email == "pending.recruiter@skillproof.example")
        )
        assert pending is not None
        assert (
            self.client.post(
                f"/api/v1/admin/recruiters/{pending.id}/decide",
                json={"decision": "approved"},
                headers={"X-CSRF-Token": admin_csrf},
            ).status_code
            == 200
        )
        self._login(self.client, "pending.recruiter@skillproof.example")
        assert self.client.get(f"/api/v1/recruiter/jobs/{job.id}/applicants").status_code == 404
        assert self.client.get(f"/api/v1/evidence/{v1['id']}/download").status_code == 404

    def test_skillbarter_direct_exchange_concurrent_booking_and_settlement(self) -> None:
        sql = self.db.scalar(select(Skill).where(Skill.slug == "sql"))
        react = self.db.scalar(select(Skill).where(Skill.slug == "react"))
        maya = self.db.scalar(select(User).where(User.email == "maya.patel@skillproof.example"))
        arjun = self.db.scalar(select(User).where(User.email == "arjun.nair@skillproof.example"))
        assert sql and react and maya and arjun

        # Maya searches SQL educators -> Arjun (SQL 82 verified) is listed; Maya (SQL 45) is not.
        maya_csrf = self._login(self.client, "maya.patel@skillproof.example")
        educators = self.client.get("/api/v1/educators?skill_slug=sql").json()
        assert [e["display_name"] for e in educators] == ["Arjun N."]

        # Direct exchange: Arjun teaches Maya SQL, Maya teaches Arjun React -> 0 credits moved!
        dx = self.client.post(
            "/api/v1/sessions",
            json={
                "mode": "direct_exchange",
                "educator_user_id": str(arjun.id),
                "skill_id": str(sql.id),
                "exchange_skill_id": str(react.id),
                "duration_minutes": 60,
                "topic_notes": "SQL joins for React hooks walkthrough",
            },
            headers={"X-CSRF-Token": maya_csrf, "Idempotency-Key": f"dx-{uuid.uuid4()}"},
        )
        assert dx.status_code == 201, dx.text
        assert self.client.get("/api/v1/wallet").json()["reserved_minutes"] == 0

        # Double-spend protection: two concurrent 90-min credit bookings on 120-min wallet
        def _book(key: str) -> int:
            with TestClient(self.app, base_url="https://testserver") as c:
                csrf = self._login(c, "maya.patel@skillproof.example")
                r = c.post(
                    "/api/v1/sessions",
                    json={
                        "mode": "credits",
                        "educator_user_id": str(arjun.id),
                        "skill_id": str(sql.id),
                        "duration_minutes": 90,
                    },
                    headers={"X-CSRF-Token": csrf, "Idempotency-Key": key},
                )
                return r.status_code

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            statuses = sorted(pool.map(_book, ["book-a", "book-b"]))
        assert statuses == [201, 409]

        # Retrieve the single booked credit session
        sessions = self.client.get("/api/v1/sessions?role=learner").json()
        credit_sess = next(s for s in sessions if s["mode"] == "credits")
        sess_id = credit_sess["id"]

        # Arjun accepts, Maya confirms once, then 8 concurrent confirms from Arjun settle EXACTLY ONCE
        arjun_csrf = self._login(self.client, "arjun.nair@skillproof.example")
        assert (
            self.client.post(
                f"/api/v1/sessions/{sess_id}/accept", headers={"X-CSRF-Token": arjun_csrf}
            ).status_code
            == 200
        )

        maya_csrf = self._login(self.client, "maya.patel@skillproof.example")
        assert (
            self.client.post(
                f"/api/v1/sessions/{sess_id}/confirm",
                json={"notes": "Great SQL walkthrough"},
                headers={"X-CSRF-Token": maya_csrf},
            ).status_code
            == 200
        )

        def _confirm_arjun(_i: int) -> int:
            with TestClient(self.app, base_url="https://testserver") as c:
                csrf = self._login(c, "arjun.nair@skillproof.example")
                r = c.post(
                    f"/api/v1/sessions/{sess_id}/confirm",
                    json={"notes": "Completed"},
                    headers={"X-CSRF-Token": csrf},
                )
                return r.status_code

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            conf_codes = list(pool.map(_confirm_arjun, range(8)))
        assert all(code == 200 for code in conf_codes)

        # Verify atomic reconciliation: Maya 120 - 90 = 30, Arjun 120 + 90 = 210
        check_db = self.factory()
        try:
            mw = check_db.scalar(select(Wallet).where(Wallet.user_id == maya.id))
            aw = check_db.scalar(select(Wallet).where(Wallet.user_id == arjun.id))
            assert mw and aw
            assert mw.balance_minutes == 30 and mw.reserved_minutes == 0
            assert aw.balance_minutes == 210 and aw.reserved_minutes == 0
            m_sum = int(
                check_db.scalar(
                    select(func.coalesce(func.sum(LedgerTransaction.delta_minutes), 0)).where(
                        LedgerTransaction.wallet_id == mw.id
                    )
                )
                or 0
            )
            a_sum = int(
                check_db.scalar(
                    select(func.coalesce(func.sum(LedgerTransaction.delta_minutes), 0)).where(
                        LedgerTransaction.wallet_id == aw.id
                    )
                )
                or 0
            )
            assert m_sum == 30
            assert a_sum == 210

            # Exactly 1 debit + 1 credit settlement row created!
            debits = check_db.scalars(
                select(LedgerTransaction).where(
                    LedgerTransaction.session_id == uuid.UUID(sess_id),
                    LedgerTransaction.tx_type == "settlement_debit",
                )
            ).all()
            credits = check_db.scalars(
                select(LedgerTransaction).where(
                    LedgerTransaction.session_id == uuid.UUID(sess_id),
                    LedgerTransaction.tx_type == "settlement_credit",
                )
            ).all()
            assert len(debits) == 1
            assert len(credits) == 1

            # Crucial invariant: session NEVER changes a skill score!
            maya_sql = check_db.scalar(
                select(CandidateSkill).where(
                    CandidateSkill.user_id == maya.id, CandidateSkill.skill_id == sql.id
                )
            )
            assert maya_sql is not None and maya_sql.score == Decimal("45.00")
        finally:
            check_db.close()

    def test_session_cancel_and_dispute_split_resolution(self) -> None:
        sql = self.db.scalar(select(Skill).where(Skill.slug == "sql"))
        arjun = self.db.scalar(select(User).where(User.email == "arjun.nair@skillproof.example"))
        assert sql and arjun

        # Cancel releases reservation cleanly
        maya_csrf = self._login(self.client, "maya.patel@skillproof.example")
        s1 = self.client.post(
            "/api/v1/sessions",
            json={
                "mode": "credits",
                "educator_user_id": str(arjun.id),
                "skill_id": str(sql.id),
                "duration_minutes": 30,
            },
            headers={"X-CSRF-Token": maya_csrf},
        ).json()
        assert self.client.get("/api/v1/wallet").json()["reserved_minutes"] == 30
        self.client.post(f"/api/v1/sessions/{s1['id']}/cancel", headers={"X-CSRF-Token": maya_csrf})
        w = self.client.get("/api/v1/wallet").json()
        assert w["reserved_minutes"] == 0 and w["available_minutes"] == 120

        # Open dispute -> Admin resolves 20 refund / 40 payout split on 60 min session
        s2 = self.client.post(
            "/api/v1/sessions",
            json={
                "mode": "credits",
                "educator_user_id": str(arjun.id),
                "skill_id": str(sql.id),
                "duration_minutes": 60,
            },
            headers={"X-CSRF-Token": maya_csrf},
        ).json()
        arjun_csrf = self._login(self.client, "arjun.nair@skillproof.example")
        self.client.post(f"/api/v1/sessions/{s2['id']}/accept", headers={"X-CSRF-Token": arjun_csrf})

        maya_csrf = self._login(self.client, "maya.patel@skillproof.example")
        disp = self.client.post(
            f"/api/v1/sessions/{s2['id']}/disputes",
            json={"reason": "Session ended 20 minutes early due to audio issue."},
            headers={"X-CSRF-Token": maya_csrf},
        ).json()

        admin_csrf = self._login(self.client, "admin@skillproof.example")
        res = self.client.post(
            f"/api/v1/admin/disputes/{disp['id']}/resolve",
            json={
                "resolution_type": "split",
                "learner_refund_minutes": 20,
                "educator_payout_minutes": 40,
                "resolution_notes": "Pro-rated based on attended time.",
            },
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert res.status_code == 200
        self._login(self.client, "maya.patel@skillproof.example")
        mw = self.client.get("/api/v1/wallet").json()
        assert mw["balance_minutes"] == 80 and mw["reserved_minutes"] == 0
        self._login(self.client, "arjun.nair@skillproof.example")
        aw = self.client.get("/api/v1/wallet").json()
        assert aw["balance_minutes"] == 160 and aw["reserved_minutes"] == 0
