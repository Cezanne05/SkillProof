"""Slices 5-7 tests: Decimal scoring engine, assessments, mentor finalization, Ollama fallback, credentials."""

import os
import uuid
from collections.abc import Generator
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, sessionmaker

import app.core.models  # noqa: F401
from alembic import command
from app.cli import main as cli_main
from app.core.config import get_settings
from app.core.db import get_db
from app.infra.storage import LocalPrivateStorage
from app.main import create_app
from app.modules.accounts.dependencies import get_email_sender
from app.modules.accounts.seed import DEMO_PASSWORD, seed_accounts
from app.modules.assessments.models import ScoringConfigVersion
from app.modules.assessments.scoring import (
    ComponentInput,
    ScoringConfigValues,
    compute_evaluation_score,
    compute_mcq_score,
    suggest_practical_score,
)
from app.modules.credentials.models import Credential
from app.modules.identity.router import get_storage
from app.modules.proofchain.models import Skill

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://skillproof:change_me_dev_only@127.0.0.1:5432/skillproof_test",
)

DEFAULT_CFG = ScoringConfigValues(
    weights={
        "practical_assessment": Decimal("30"),
        "project_quality": Decimal("25"),
        "project_defence": Decimal("20"),
        "individual_contribution": Decimal("15"),
        "mentor_evaluation": Decimal("10"),
    },
    min_verified_coverage_pct=Decimal("55"),
    min_teaching_score=Decimal("70"),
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


def test_scoring_engine_missing_is_unverified_never_zero() -> None:
    empty = compute_evaluation_score([], DEFAULT_CFG)
    assert empty.computed_score is None
    assert empty.coverage_pct == Decimal("0.00")
    assert empty.verification_status == "unverified"

    only_practical = compute_evaluation_score(
        [ComponentInput("practical_assessment", Decimal("90"))], DEFAULT_CFG
    )
    assert only_practical.computed_score == Decimal("90.00")
    assert only_practical.coverage_pct == Decimal("30.00")
    assert only_practical.verification_status == "unverified"

    # 30% + 20% = 50% < 55% -> unverified
    fifty_pct = compute_evaluation_score(
        [
            ComponentInput("practical_assessment", Decimal("80")),
            ComponentInput("project_defence", Decimal("60")),
        ],
        DEFAULT_CFG,
    )
    assert fifty_pct.coverage_pct == Decimal("50.00")
    assert fifty_pct.computed_score == Decimal("72.00")
    assert fifty_pct.verification_status == "unverified"

    # 30% + 25% = 55% >= 55% with practical + 1 other -> verified!
    fifty_five = compute_evaluation_score(
        [
            ComponentInput("practical_assessment", Decimal("80")),
            ComponentInput("project_quality", Decimal("60")),
        ],
        DEFAULT_CFG,
    )
    assert fifty_five.coverage_pct == Decimal("55.00")
    assert fifty_five.verification_status == "verified"
    assert fifty_five.computed_score == Decimal("70.91")

    # Project components = 70% coverage WITHOUT practical -> STILL unverified!
    no_practical = compute_evaluation_score(
        [
            ComponentInput("project_quality", Decimal("95")),
            ComponentInput("project_defence", Decimal("90")),
            ComponentInput("individual_contribution", Decimal("85")),
            ComponentInput("mentor_evaluation", Decimal("80")),
        ],
        DEFAULT_CFG,
    )
    assert no_practical.coverage_pct == Decimal("70.00")
    assert no_practical.has_practical is False
    assert no_practical.verification_status == "unverified"

    assert compute_mcq_score([{"id": "q1", "correct_option_id": "a"}], {"q1": "a"}) == Decimal("100.00")
    assert suggest_practical_score(Decimal("80"), Decimal("90")) == Decimal("86.00")


class _NoopEmail:
    def send(self, *, to_email: str, subject: str, body: str) -> None:
        _ = (to_email, subject, body)


@pytest.mark.skipif(not _pg_available(), reason="PostgreSQL test DB unreachable.")
class TestPhase2Postgres:
    @pytest.fixture(autouse=True)
    def setup_db(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> Generator[None, None, None]:
        backend_dir = Path(__file__).resolve().parent.parent
        alembic_cfg = Config(str(backend_dir / "alembic.ini"))
        alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
        priv = tmp_path / "keys" / "ed25519_private.pem"
        pub = tmp_path / "keys" / "ed25519_public.pem"
        monkeypatch.setenv("DATABASE_URL", TEST_DB_URL)
        monkeypatch.setenv("FRONTEND_ORIGIN", "https://testserver")
        monkeypatch.setenv("SESSION_COOKIE_SECURE", "true")
        monkeypatch.setenv("PRIVATE_STORAGE_ROOT", str(tmp_path / "storage"))
        monkeypatch.setenv("CREDENTIAL_SIGNING_PRIVATE_KEY_PATH", str(priv))
        monkeypatch.setenv("CREDENTIAL_SIGNING_PUBLIC_KEY_PATH", str(pub))
        monkeypatch.setenv("OLLAMA_ENABLED", "false")
        get_settings.cache_clear()
        cli_main(["generate-signing-keys"])
        command.upgrade(alembic_cfg, "head")

        engine = create_engine(TEST_DB_URL, pool_pre_ping=True, future=True)
        with engine.begin() as conn:
            from tests.db_helpers import TRUNCATE_ALL_SQL

            conn.execute(text(TRUNCATE_ALL_SQL))
        factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
        self.db: Session = factory()
        self.storage = LocalPrivateStorage(tmp_path / "storage")
        seed_accounts(self.db)

        app = create_app()
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_email_sender] = lambda: _NoopEmail()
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

    def test_assessment_mentor_finalize_ollama_offline_and_credential_revocation(self) -> None:
        # DB rejects scoring config weights not summing to 100
        with pytest.raises(IntegrityError):
            self.db.add(
                ScoringConfigVersion(
                    version_number=99,
                    practical_assessment_weight=Decimal("30.00"),
                    project_quality_weight=Decimal("30.00"),
                    project_defence_weight=Decimal("20.00"),
                    individual_contribution_weight=Decimal("15.00"),
                    mentor_evaluation_weight=Decimal("10.00"),
                    is_active=False,
                )
            )
            self.db.commit()
        self.db.rollback()

        # Candidate takes REST APIs assessment (answer keys stripped from public payload)
        maya_csrf = self._login("maya.patel@skillproof.example")
        asm = self.client.get("/api/v1/assessments/rest-apis")
        assert asm.status_code == 200
        assert "correct_option_id" not in asm.text

        sub = self.client.post(
            "/api/v1/assessments/rest-apis/attempts",
            data={
                "answers_json": '{"a1":"b","a2":"a","a3":"b"}',
                "task_submission_text": (
                    "Versioned /api/v1 endpoints with Pydantic schemas, CSRF, RBAC, "
                    "pagination envelope, and consistent error codes."
                ),
            },
            headers={"X-CSRF-Token": maya_csrf},
        )
        assert sub.status_code == 201, sub.text
        assert sub.json()["mcq_score"] == 100.0

        # Non-mentor cannot view mentor queue
        assert self.client.get("/api/v1/mentor/queue").status_code == 403

        # Mentor reviews queue & calls AI suggest (Ollama disabled -> graceful fallback)
        mentor_csrf = self._login("mentor@skillproof.example")
        queue = self.client.get("/api/v1/mentor/queue").json()
        assert len(queue) == 1
        assignment_id = queue[0]["assignment_id"]

        ai = self.client.post(
            f"/api/v1/mentor/assignments/{assignment_id}/ai-suggest",
            json={"mode": "defence_questions"},
            headers={"X-CSRF-Token": mentor_csrf},
        )
        assert ai.status_code == 200
        assert ai.json()["available"] is False
        assert ai.json()["advisory_only"] is True

        detail = self.client.get(f"/api/v1/mentor/assignments/{assignment_id}").json()
        eval_id = detail["evaluations"][0]["id"]

        # Finalize evaluation as approved with practical (30%) + project_quality (25%) = 55% verified
        fin = self.client.post(
            f"/api/v1/mentor/evaluations/{eval_id}/finalize",
            json={
                "decision": "approve",
                "mentor_task_score": 80,
                "defence_notes": "Solid HTTP semantics explanation.",
                "mentor_feedback": "Verified REST APIs competence.",
                "components": [
                    {"component_key": "practical_assessment", "score": 88},
                    {"component_key": "project_quality", "score": 80},
                    {"component_key": "project_defence", "score": None},
                    {"component_key": "individual_contribution", "score": None},
                    {"component_key": "mentor_evaluation", "score": None},
                ],
            },
            headers={"X-CSRF-Token": mentor_csrf},
        )
        assert fin.status_code == 200, fin.text
        fin_json = fin.json()
        assert fin_json["verification_status"] == "verified"
        assert fin_json["coverage_pct"] == 55.0
        cred_token = fin_json["issued_credential_token"]
        assert cred_token

        # DB trigger blocks editing finalized evaluation
        with pytest.raises(DBAPIError, match="immutable"):
            self.db.execute(
                text("UPDATE evaluations SET mentor_feedback = 'hacked' WHERE id = :id"),
                {"id": uuid.UUID(eval_id)},
            )
            self.db.commit()
        self.db.rollback()

        # Public credential check requires NO auth and leaks NO private fields
        self.client.cookies.clear()
        pub_check = self.client.get(f"/api/v1/credentials/verify/{cred_token}")
        assert pub_check.status_code == 200
        pub_data = pub_check.json()
        assert pub_data["status"] == "active"
        assert pub_data["signature_valid"] is True
        assert pub_data["holder_display_name"] == "Maya P."
        assert "maya.patel@skillproof.example" not in pub_check.text
        assert "full_name" not in pub_data
        assert "mentor_feedback" not in pub_data

        # Tampering credential payload invalidates signature check
        cred_row = self.db.scalar(select(Credential).where(Credential.public_token == cred_token))
        assert cred_row is not None
        tampered = dict(cred_row.payload_json)
        tampered["score"] = 100.0
        cred_row.payload_json = tampered
        self.db.commit()
        tampered_check = self.client.get(f"/api/v1/credentials/verify/{cred_token}").json()
        assert tampered_check["signature_valid"] is False

        # Restore payload & revoke via admin
        tampered["score"] = fin_json["computed_score"]
        cred_row.payload_json = tampered
        self.db.commit()

        admin_csrf = self._login("admin@skillproof.example")
        rev = self.client.post(
            f"/api/v1/admin/credentials/{cred_row.id}/revoke",
            json={"reason_code": "INTEGRITY_REVIEW", "notes": "Private admin note"},
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert rev.status_code == 200

        self.client.cookies.clear()
        after_rev = self.client.get(f"/api/v1/credentials/verify/{cred_token}").json()
        assert after_rev["status"] == "revoked"
        assert after_rev["revocation_reason_code"] == "INTEGRITY_REVIEW"
        assert "Private admin note" not in str(after_rev)

        # Ensure Passport shows distinct score/coverage/verification for Maya
        self._login("maya.patel@skillproof.example")
        passport = self.client.get("/api/v1/passport").json()
        assert len(passport["skills"]) == 6
        rest_entry = next(s for s in passport["skills"] if s["skill_slug"] == "rest-apis")
        assert rest_entry["verification_status"] == "verified"
        assert rest_entry["coverage_pct"] == 55.0

    def test_reassessment_carries_forward_prior_project_components(self) -> None:
        # Maya starts with SQL 45 verified (70% coverage: practical + project_quality + contribution)
        maya_csrf = self._login("maya.patel@skillproof.example")
        sub = self.client.post(
            "/api/v1/assessments/sql/attempts",
            data={
                "answers_json": '{"s1":"a","s2":"b","s3":"a"}',
                "task_submission_text": (
                    "Append-only ledger table with ascending wallet lock order and "
                    "reconciliation SUM(delta_minutes) query with wallet_id index."
                ),
            },
            headers={"X-CSRF-Token": maya_csrf},
        )
        assert sub.status_code == 201

        mentor_csrf = self._login("mentor@skillproof.example")
        queue = self.client.get("/api/v1/mentor/queue").json()
        assignment_id = queue[0]["assignment_id"]
        detail = self.client.get(f"/api/v1/mentor/assignments/{assignment_id}").json()
        ev_draft = detail["evaluations"][0]
        assert ev_draft["revision_number"] == 2
        assert ev_draft["supersedes_evaluation_id"] is not None

        pq = next(c for c in ev_draft["components"] if c["component_key"] == "project_quality")
        assert pq["carried_forward"] is True
        assert pq["score"] == 45.0

        # Finalizing with improved practical score (95) keeps carried-forward project components
        # so coverage stays 70% (verified) rather than dropping below 55%!
        fin = self.client.post(
            f"/api/v1/mentor/evaluations/{ev_draft['id']}/finalize",
            json={
                "decision": "approve",
                "mentor_task_score": 95,
                "mentor_feedback": "Strong improvement on SQL reassessment!",
                "components": [
                    {"component_key": "practical_assessment", "score": 95},
                    {"component_key": "project_quality", "score": 45},
                    {"component_key": "project_defence", "score": None},
                    {"component_key": "individual_contribution", "score": 45},
                    {"component_key": "mentor_evaluation", "score": None},
                ],
            },
            headers={"X-CSRF-Token": mentor_csrf},
        )
        assert fin.status_code == 200
        assert fin.json()["verification_status"] == "verified"
        assert fin.json()["coverage_pct"] == 70.0
        assert fin.json()["computed_score"] > 45.0
        assert self.db.scalar(select(Skill).where(Skill.slug == "sql")) is not None
