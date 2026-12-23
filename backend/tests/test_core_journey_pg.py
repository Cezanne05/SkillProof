"""Full end-to-end Section 3 acceptance journey test on real PostgreSQL 16 (Slice 11)."""

import os
import re
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker

import app.core.models  # noqa: F401
from alembic import command
from app.cli import main as cli_main
from app.core.config import get_settings
from app.core.db import get_db
from app.infra.storage import LocalPrivateStorage
from app.main import create_app
from app.modules.accounts.dependencies import get_email_sender
from app.modules.accounts.models import User
from app.modules.accounts.seed import DEMO_PASSWORD, seed_accounts
from app.modules.identity.router import get_storage
from app.modules.jobs.models import Job
from app.modules.proofchain.models import Skill
from tests.db_helpers import TRUNCATE_ALL_SQL

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://skillproof:change_me_dev_only@127.0.0.1:5432/skillproof_test",
)


class _SpyEmail:
    def __init__(self) -> None:
        self.sent: list[dict[str, str]] = []

    def send(self, *, to_email: str, subject: str, body: str) -> None:
        self.sent.append({"to_email": to_email, "subject": subject, "body": body})

    def last_token_for(self, email: str) -> str:
        for msg in reversed(self.sent):
            if msg["to_email"] == email:
                m = re.search(r"token=([A-Za-z0-9_\-]+)", msg["body"])
                if m:
                    return m.group(1)
        raise AssertionError(f"Missing token for {email}")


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
def test_full_section_3_core_journey_persisted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Register -> verify -> identity -> project -> assess -> mentor -> passport ->
    job gap -> educator session -> dual confirm -> reassess -> passport updated -> apply."""
    backend_dir = Path(__file__).resolve().parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    monkeypatch.setenv("DATABASE_URL", TEST_DB_URL)
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://testserver")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "true")
    monkeypatch.setenv("PRIVATE_STORAGE_ROOT", str(tmp_path / "storage"))
    monkeypatch.setenv("CREDENTIAL_SIGNING_PRIVATE_KEY_PATH", str(tmp_path / "keys" / "priv.pem"))
    monkeypatch.setenv("CREDENTIAL_SIGNING_PUBLIC_KEY_PATH", str(tmp_path / "keys" / "pub.pem"))
    get_settings.cache_clear()
    cli_main(["generate-signing-keys"])
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(TEST_DB_URL, pool_pre_ping=True)
    with engine.begin() as conn:
        conn.execute(text(TRUNCATE_ALL_SQL))
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db: Session = factory()
    spy = _SpyEmail()
    storage = LocalPrivateStorage(tmp_path / "storage")
    seed_accounts(db)

    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_email_sender] = lambda: spy
    app.dependency_overrides[get_storage] = lambda: storage

    with TestClient(app, base_url="https://testserver") as c:
        def login(email: str, password: str = DEMO_PASSWORD) -> str:
            r = c.post("/api/v1/auth/login", json={"email": email, "password": password})
            assert r.status_code == 200, r.text
            return r.json()["csrf_token"]

        # 1. Register & verify email
        email = "journey.candidate@skillproof.example"
        reg = c.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "JourneyPassword123!",
                "full_name": "Journey Candidate",
                "display_name": "Journey C.",
                "role": "candidate",
                "age_confirmed_18_plus": True,
            },
        )
        assert reg.status_code == 201
        v_tok = spy.last_token_for(email)
        assert c.post("/api/v1/auth/verify-email", json={"token": v_tok}).status_code == 200

        # 2. Submit & manually approve college-email identity review
        cand_csrf = login(email, "JourneyPassword123!")
        id_sub = c.post(
            "/api/v1/identity/college-email",
            json={"college_email": "journey@stateuniv.edu"},
            headers={"X-CSRF-Token": cand_csrf},
        ).json()
        c_tok = spy.last_token_for("journey@stateuniv.edu")
        assert c.post("/api/v1/identity/college-email/confirm", json={"token": c_tok}).status_code == 200
        admin_csrf = login("admin@skillproof.example")
        assert (
            c.post(
                f"/api/v1/admin/identity-reviews/{id_sub['id']}/decide",
                json={"decision": "approved"},
                headers={"X-CSRF-Token": admin_csrf},
            ).status_code
            == 200
        )

        # 3. Create SQL project, upload immutable evidence, submit
        sql = db.scalar(select(Skill).where(Skill.slug == "sql"))
        job = db.scalar(select(Job).where(Job.title == "Junior Full-Stack Engineer"))
        arjun = db.scalar(select(User).where(User.email == "arjun.nair@skillproof.example"))
        assert sql and job and arjun

        cand_csrf = login(email, "JourneyPassword123!")
        proj = c.post(
            "/api/v1/projects",
            json={
                "title": "SQL Ledger Prototype",
                "description": "Schema and constraints for time-credit ledger.",
                "individual_contribution": "Authored DDL, checks, and tests.",
                "skill_ids": [str(sql.id)],
            },
            headers={"X-CSRF-Token": cand_csrf},
        ).json()
        ev1 = c.post(
            f"/api/v1/projects/{proj['id']}/evidence",
            files={"file": ("schema.txt", b"CREATE TABLE ledger (...);", "text/plain")},
            headers={"X-CSRF-Token": cand_csrf},
        ).json()
        assert (
            c.post(
                f"/api/v1/projects/{proj['id']}/submit", headers={"X-CSRF-Token": cand_csrf}
            ).status_code
            == 200
        )

        # 4. Take initial SQL practical assessment
        assert (
            c.post(
                "/api/v1/assessments/sql/attempts",
                data={
                    "answers_json": '{"s1":"b","s2":"b","s3":"a"}',
                    "task_submission_text": "Initial ledger design draft using constraints and indexes.",
                },
                headers={"X-CSRF-Token": cand_csrf},
            ).status_code
            == 201
        )

        # 5. Mentor reviews project -> low SQL score (50, verified 70% coverage)
        mentor_csrf = login("mentor@skillproof.example")
        queue = c.get("/api/v1/mentor/queue?status=assigned").json()
        proj_item = next(q for q in queue if q["kind"] == "project")
        detail = c.get(f"/api/v1/mentor/assignments/{proj_item['assignment_id']}").json()
        eval1 = detail["evaluations"][0]
        fin1 = c.post(
            f"/api/v1/mentor/evaluations/{eval1['id']}/finalize",
            json={
                "decision": "approve",
                "mentor_task_score": 50,
                "mentor_feedback": "Solid start; review wallet locking order.",
                "components": [
                    {"component_key": "practical_assessment", "score": 50},
                    {"component_key": "project_quality", "score": 50},
                    {"component_key": "project_defence", "score": None},
                    {"component_key": "individual_contribution", "score": 50},
                    {"component_key": "mentor_evaluation", "score": None},
                ],
            },
            headers={"X-CSRF-Token": mentor_csrf},
        ).json()
        assert fin1["verification_status"] == "verified"
        assert fin1["computed_score"] == 50.0
        assert fin1["issued_credential_token"]

        # 6. Compare against target job -> SQL gap recommends find_educator
        cand_csrf = login(email, "JourneyPassword123!")
        gap_before = c.get(f"/api/v1/jobs/{job.id}/gap-report").json()
        sql_before = next(r for r in gap_before["rows"] if r["skill_slug"] == "sql")
        assert sql_before["action"] == "find_educator"

        # 7. Find peer educator (Arjun), book 60-min credit session, dual confirm
        educators = c.get("/api/v1/educators?skill_slug=sql").json()
        assert any(e["display_name"] == "Arjun N." for e in educators)
        sess = c.post(
            "/api/v1/sessions",
            json={
                "mode": "credits",
                "educator_user_id": str(arjun.id),
                "skill_id": str(sql.id),
                "duration_minutes": 60,
            },
            headers={"X-CSRF-Token": cand_csrf},
        ).json()
        arjun_csrf = login("arjun.nair@skillproof.example")
        assert c.post(f"/api/v1/sessions/{sess['id']}/accept", headers={"X-CSRF-Token": arjun_csrf}).status_code == 200
        assert c.post(f"/api/v1/sessions/{sess['id']}/confirm", json={}, headers={"X-CSRF-Token": arjun_csrf}).status_code == 200
        cand_csrf = login(email, "JourneyPassword123!")
        done = c.post(f"/api/v1/sessions/{sess['id']}/confirm", json={}, headers={"X-CSRF-Token": cand_csrf}).json()
        assert done["status"] == "completed"
        assert c.get("/api/v1/wallet").json()["balance_minutes"] == 60

        # Passport still shows SQL = 50.0 (session never changes score!)
        passport_mid = c.get("/api/v1/passport").json()
        assert next(s for s in passport_mid["skills"] if s["skill_slug"] == "sql")["score"] == 50.0

        # 8. Reassess SQL -> mentor approves revision 2 with higher practical score
        assert (
            c.post(
                "/api/v1/assessments/sql/attempts",
                data={
                    "answers_json": '{"s1":"a","s2":"b","s3":"a"}',
                    "task_submission_text": "Improved ledger design with ordered row locks and indexes.",
                },
                headers={"X-CSRF-Token": cand_csrf},
            ).status_code
            == 201
        )
        mentor_csrf = login("mentor@skillproof.example")
        q2 = c.get("/api/v1/mentor/queue?status=assigned").json()
        att_item = q2[0]
        d2 = c.get(f"/api/v1/mentor/assignments/{att_item['assignment_id']}").json()
        ev2 = d2["evaluations"][0]
        assert ev2["revision_number"] == 2
        fin2 = c.post(
            f"/api/v1/mentor/evaluations/{ev2['id']}/finalize",
            json={
                "decision": "approve",
                "mentor_task_score": 96,
                "mentor_feedback": "Huge leap in relational locking mastery.",
                "components": [
                    {"component_key": "practical_assessment", "score": 96},
                    {"component_key": "project_quality", "score": 90},
                    {"component_key": "project_defence", "score": None},
                    {"component_key": "individual_contribution", "score": 85},
                    {"component_key": "mentor_evaluation", "score": None},
                ],
            },
            headers={"X-CSRF-Token": mentor_csrf},
        ).json()
        assert fin2["computed_score"] > 85.0
        assert fin2["verification_status"] == "verified"

        # 9. Passport updated with both revisions preserved, gap improved, apply to job
        cand_csrf = login(email, "JourneyPassword123!")
        passport_after = c.get("/api/v1/passport").json()
        assert len([h for h in passport_after["evaluation_history"] if h["skill_slug"] == "sql"]) == 2
        gap_after = c.get(f"/api/v1/jobs/{job.id}/gap-report").json()
        assert gap_after["match_pct"] > gap_before["match_pct"]
        assert next(r for r in gap_after["rows"] if r["skill_slug"] == "sql")["action"] == "meets"

        app_res = c.post(
            f"/api/v1/jobs/{job.id}/applications",
            json={
                "cover_note": "Completed SQL peer session and reassessment.",
                "shared_evidence_version_ids": [ev1["id"]],
                "shared_credential_ids": [],
            },
            headers={"X-CSRF-Token": cand_csrf},
        )
        assert app_res.status_code == 201

    db.close()
    engine.dispose()
    get_settings.cache_clear()
