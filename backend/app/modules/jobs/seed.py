"""Idempotent synthetic seed for published jobs matching docs/DATABASE.md."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.modules.accounts.models import User
from app.modules.jobs.models import Job, JobSkillRequirement
from app.modules.proofchain.models import Skill

SYNTHETIC_JOBS = [
    {
        "title": "Junior Full-Stack Engineer",
        "company_name": "Northstar Civic Tech (Synthetic)",
        "location": "Remote / Bengaluru",
        "employment_type": "Full-time",
        "description": (
            "Build accessible React interfaces and Python/SQL APIs with strong testing habits. "
            "Matching is advisory only — candidates with gaps are welcome to apply."
        ),
        "requirements": [
            ("react", Decimal("75"), Decimal("3")),
            ("sql", Decimal("70"), Decimal("3")),
            ("rest-apis", Decimal("70"), Decimal("2")),
        ],
    },
    {
        "title": "Backend API Intern",
        "company_name": "Meridian Data Systems (Synthetic)",
        "location": "Hybrid / Pune",
        "employment_type": "Internship",
        "description": (
            "Work on versioned REST services, PostgreSQL schema migrations, and Docker dev stacks."
        ),
        "requirements": [
            ("python", Decimal("65"), Decimal("3")),
            ("sql", Decimal("65"), Decimal("2")),
            ("docker", Decimal("60"), Decimal("1")),
        ],
    },
]


def seed_jobs(db: Session) -> dict[str, int]:
    recruiter = db.scalar(select(User).where(User.email == "recruiter@skillproof.example"))
    if recruiter is None:
        return {"created": 0, "skipped": 0}
    skills = {s.slug: s for s in db.scalars(select(Skill)).all()}
    now = utc_now()
    created = 0
    skipped = 0

    for spec in SYNTHETIC_JOBS:
        exists = db.scalar(
            select(Job.id).where(
                Job.recruiter_user_id == recruiter.id, Job.title == spec["title"]
            )
        )
        if exists is not None:
            skipped += 1
            continue
        job = Job(
            recruiter_user_id=recruiter.id,
            title=spec["title"],
            company_name=spec["company_name"],
            location=spec["location"],
            employment_type=spec["employment_type"],
            description=spec["description"],
            status="published",
            published_at=now,
        )
        db.add(job)
        db.flush()
        for slug, req_score, weight in spec["requirements"]:
            skill = skills.get(slug)
            if skill is None:
                continue
            db.add(
                JobSkillRequirement(
                    job_id=job.id,
                    skill_id=skill.id,
                    required_score=req_score,
                    importance_weight=weight,
                )
            )
        created += 1

    db.commit()
    return {"created": created, "skipped": skipped}
