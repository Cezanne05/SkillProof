"""Cross-cutting RBAC & unauthorized-access security matrix (Slice 12)."""

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

import app.core.models  # noqa: F401
from alembic import command
from app.core.config import get_settings
from app.core.db import get_db
from app.main import create_app
from app.modules.accounts.seed import DEMO_PASSWORD, seed_accounts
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


@pytest.mark.skipif(not _pg_available(), reason="PostgreSQL test DB unreachable.")
def test_unauthorized_access_matrix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    backend_dir = Path(__file__).resolve().parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    monkeypatch.setenv("DATABASE_URL", TEST_DB_URL)
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://testserver")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "true")
    monkeypatch.setenv("PRIVATE_STORAGE_ROOT", str(tmp_path / "storage"))
    get_settings.cache_clear()
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(TEST_DB_URL, pool_pre_ping=True)
    with engine.begin() as conn:
        conn.execute(text(TRUNCATE_ALL_SQL))
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db: Session = factory()
    seed_accounts(db)

    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        yield db

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app, base_url="https://testserver") as client:
        # Unauthenticated must get 401 on every private endpoint
        for path in (
            "/api/v1/auth/me",
            "/api/v1/passport",
            "/api/v1/projects",
            "/api/v1/assessments",
            "/api/v1/educators",
            "/api/v1/sessions",
            "/api/v1/wallet",
            "/api/v1/mentor/queue",
            "/api/v1/recruiter/jobs",
            "/api/v1/admin/identity-reviews",
            "/api/v1/admin/recruiters",
            "/api/v1/admin/disputes",
            "/api/v1/admin/credentials",
            "/api/v1/admin/scoring-configs",
            "/api/v1/admin/audit-logs",
        ):
            assert client.get(path).status_code == 401, f"Expected 401 on {path}"

        # Candidate blocked from mentor, recruiter, and all admin endpoints
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "maya.patel@skillproof.example", "password": DEMO_PASSWORD},
            ).status_code
            == 200
        )
        for path in (
            "/api/v1/mentor/queue",
            "/api/v1/recruiter/jobs",
            "/api/v1/admin/identity-reviews",
            "/api/v1/admin/recruiters",
            "/api/v1/admin/disputes",
            "/api/v1/admin/credentials",
            "/api/v1/admin/scoring-configs",
            "/api/v1/admin/audit-logs",
        ):
            assert client.get(path).status_code == 403, f"Expected 403 for candidate on {path}"

        # Mentor blocked from admin and recruiter endpoints
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "mentor@skillproof.example", "password": DEMO_PASSWORD},
            ).status_code
            == 200
        )
        assert client.get("/api/v1/mentor/queue").status_code == 200
        assert client.get("/api/v1/recruiter/jobs").status_code == 403
        assert client.get("/api/v1/admin/audit-logs").status_code == 403

        # Pending recruiter blocked from recruiter jobs
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "pending.recruiter@skillproof.example", "password": DEMO_PASSWORD},
            ).status_code
            == 200
        )
        assert client.get("/api/v1/recruiter/jobs").status_code == 403

        # Admin allowed admin endpoints
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "admin@skillproof.example", "password": DEMO_PASSWORD},
            ).status_code
            == 200
        )
        assert client.get("/api/v1/admin/audit-logs").status_code == 200
        assert client.get("/api/v1/admin/scoring-configs").status_code == 200

    db.close()
    engine.dispose()
    get_settings.cache_clear()
