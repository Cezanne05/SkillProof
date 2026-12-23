"""Idempotent seed helpers for skills catalog (and optional sample ProofChain records)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.proofchain.models import Skill

SYNTHETIC_SKILLS = [
    (
        "react",
        "React",
        "Frontend",
        "Building accessible component trees, hooks, state management, and client routing.",
    ),
    (
        "sql",
        "SQL",
        "Data",
        "Relational schema design, joins, aggregation, indexing, and transactional integrity.",
    ),
    (
        "rest-apis",
        "REST APIs",
        "Backend",
        "Resource modelling, HTTP semantics, validation, pagination, auth, and error envelopes.",
    ),
    (
        "python",
        "Python",
        "Backend",
        "Clean typed Python, testing, data processing, and service layer architecture.",
    ),
    (
        "typescript",
        "TypeScript",
        "Frontend",
        "Strict static typing, discriminated unions, generics, and safe API contracts.",
    ),
    (
        "docker",
        "Docker",
        "DevOps",
        "Multi-stage container builds, Compose orchestration, volumes, and health checks.",
    ),
]


def seed_skills(db: Session) -> dict[str, int]:
    created = 0
    skipped = 0
    for slug, name, category, description in SYNTHETIC_SKILLS:
        existing = db.scalar(select(Skill).where(Skill.slug == slug))
        if existing is not None:
            skipped += 1
            continue
        db.add(
            Skill(
                slug=slug,
                name=name,
                category=category,
                description=description,
                is_active=True,
            )
        )
        created += 1
    db.commit()
    return {"created": created, "skipped": skipped}
