"""Idempotent seed for provisional scoring config v1 and practical assessments (no code exec)."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.assessments.models import Assessment, ScoringConfigVersion
from app.modules.proofchain.models import Skill

SYNTHETIC_ASSESSMENTS: dict[str, dict] = {
    "react": {
        "title": "React Practical Check (v1)",
        "instructions": (
            "Answer the conceptual questions and describe your implementation approach for the "
            "task below. No code is executed on the server; a mentor reviews your submission."
        ),
        "questions": [
            {
                "id": "r1",
                "prompt": "Why should list items in React use stable unique keys instead of array indexes?",
                "options": [
                    {"id": "a", "text": "To make CSS class names shorter"},
                    {"id": "b", "text": "So reconciliation preserves component state and identity across reorders"},
                    {"id": "c", "text": "Because JSX forbids integer keys"},
                ],
                "correct_option_id": "b",
            },
            {
                "id": "r2",
                "prompt": "Which attribute ensures screen readers announce an async error banner immediately?",
                "options": [
                    {"id": "a", "text": "role=\"alert\""},
                    {"id": "b", "text": "data-error=\"true\""},
                    {"id": "c", "text": "tabIndex={-1}"},
                ],
                "correct_option_id": "a",
            },
            {
                "id": "r3",
                "prompt": "When should you lift state up to a parent component?",
                "options": [
                    {"id": "a", "text": "Whenever two sibling components must stay synchronized"},
                    {"id": "b", "text": "For every single input field globally"},
                    {"id": "c", "text": "Only inside Server Components"},
                ],
                "correct_option_id": "a",
            },
        ],
        "task_prompt": (
            "Design an accessible filterable data table with loading, empty, and error states. "
            "Explain state boundaries, keyboard navigation, and how you avoid stale async updates."
        ),
    },
    "sql": {
        "title": "SQL & Relational Integrity Check (v1)",
        "instructions": (
            "Complete the questions and write out your schema/query reasoning. "
            "A mentor scores the task manually — no SQL runs on the server."
        ),
        "questions": [
            {
                "id": "s1",
                "prompt": "Which lock pattern prevents deadlocks when transferring between two wallets?",
                "options": [
                    {"id": "a", "text": "Lock rows in ascending wallet.id order with SELECT ... FOR UPDATE"},
                    {"id": "b", "text": "Run two separate transactions without locks"},
                    {"id": "c", "text": "Read balances in the browser before submitting"},
                ],
                "correct_option_id": "a",
            },
            {
                "id": "s2",
                "prompt": "What guarantees a candidate can apply to a job at most once under concurrency?",
                "options": [
                    {"id": "a", "text": "Hiding the Apply button with React state"},
                    {"id": "b", "text": "A database UNIQUE(job_id, candidate_user_id) constraint"},
                    {"id": "c", "text": "Checking count(*) inside a separate read query"},
                ],
                "correct_option_id": "b",
            },
            {
                "id": "s3",
                "prompt": "How do you distinguish an unverified value from a zero score in SQL?",
                "options": [
                    {"id": "a", "text": "Store NULL with an explicit status column"},
                    {"id": "b", "text": "Store 0 and guess later"},
                    {"id": "c", "text": "Store -1 as a magic number"},
                ],
                "correct_option_id": "a",
            },
        ],
        "task_prompt": (
            "Explain how you would model an append-only ledger table and write a query to "
            "reconcile wallet balances against ledger deltas, including indexes you would add."
        ),
    },
    "rest-apis": {
        "title": "REST API Design Check (v1)",
        "instructions": "Answer the questions and draft an API contract response for mentor review.",
        "questions": [
            {
                "id": "a1",
                "prompt": "Which HTTP status code best fits a duplicate job application violating a UNIQUE constraint?",
                "options": [
                    {"id": "a", "text": "200 OK"},
                    {"id": "b", "text": "409 Conflict"},
                    {"id": "c", "text": "302 Found"},
                ],
                "correct_option_id": "b",
            },
            {
                "id": "a2",
                "prompt": "What prevents duplicate credit settlements on retried POST requests?",
                "options": [
                    {"id": "a", "text": "An Idempotency-Key persisted with a UNIQUE constraint"},
                    {"id": "b", "text": "Longer HTTP timeouts"},
                    {"id": "c", "text": "CORS headers"},
                ],
                "correct_option_id": "a",
            },
            {
                "id": "a3",
                "prompt": "Why should private file downloads set X-Content-Type-Options: nosniff?",
                "options": [
                    {"id": "a", "text": "To compress PDF bytes"},
                    {"id": "b", "text": "To prevent browsers from MIME-sniffing uploads as executable HTML/JS"},
                    {"id": "c", "text": "To enable browser caching"},
                ],
                "correct_option_id": "b",
            },
        ],
        "task_prompt": (
            "Design the request validation, authorization checks, pagination shape, and error "
            "envelope for a versioned /api/v1 resource serving private documents."
        ),
    },
    "python": {
        "title": "Python Service Design Check (v1)",
        "instructions": "Answer the questions and describe your Python design for mentor review.",
        "questions": [
            {
                "id": "p1",
                "prompt": "Which numeric type avoids floating-point drift in weighted score math?",
                "options": [
                    {"id": "a", "text": "float"},
                    {"id": "b", "text": "decimal.Decimal"},
                    {"id": "c", "text": "str"},
                ],
                "correct_option_id": "b",
            },
            {
                "id": "p2",
                "prompt": "Why use hmac.compare_digest when verifying hashes or CSRF tokens?",
                "options": [
                    {"id": "a", "text": "It is faster than =="},
                    {"id": "b", "text": "Constant-time comparison mitigates timing side-channels"},
                    {"id": "c", "text": "It encrypts the inputs"},
                ],
                "correct_option_id": "b",
            },
        ],
        "task_prompt": (
            "Describe how you would structure a modular FastAPI domain service with Pydantic "
            "validation, clean transaction boundaries, and pytest fixtures."
        ),
    },
    "typescript": {
        "title": "TypeScript Safety Check (v1)",
        "instructions": "Answer the questions and explain your typing approach for mentor grading.",
        "questions": [
            {
                "id": "t1",
                "prompt": "Which option models loading/empty/error/ready UI states without impossible flags?",
                "options": [
                    {"id": "a", "text": "A discriminated union type"},
                    {"id": "b", "text": "Four independent booleans"},
                    {"id": "c", "text": "any"},
                ],
                "correct_option_id": "a",
            },
            {
                "id": "t2",
                "prompt": "What does strict: true help catch at compile time?",
                "options": [
                    {"id": "a", "text": "Unchecked null/undefined accesses and implicit any types"},
                    {"id": "b", "text": "Server database deadlocks"},
                    {"id": "c", "text": "Network latency"},
                ],
                "correct_option_id": "a",
            },
        ],
        "task_prompt": (
            "Explain how you type a shared fetch wrapper that attaches CSRF headers safely and "
            "parses a structured backend error envelope."
        ),
    },
    "docker": {
        "title": "Docker & Compose Check (v1)",
        "instructions": "Answer the questions and explain your container setup for mentor grading.",
        "questions": [
            {
                "id": "d1",
                "prompt": "Why run container processes as a non-root user?",
                "options": [
                    {"id": "a", "text": "To reduce blast radius if the app process is compromised"},
                    {"id": "b", "text": "To make images larger"},
                    {"id": "c", "text": "To disable volume mounts"},
                ],
                "correct_option_id": "a",
            },
            {
                "id": "d2",
                "prompt": "Why use depends_on with service_healthy for backend -> postgres?",
                "options": [
                    {"id": "a", "text": "To wait until PostgreSQL actually accepts connections"},
                    {"id": "b", "text": "To bypass migrations"},
                    {"id": "c", "text": "To expose port 5432 publicly"},
                ],
                "correct_option_id": "a",
            },
        ],
        "task_prompt": (
            "Describe a Docker Compose setup with persistent database volumes, private file "
            "storage outside the web root, health checks, and an optional AI service profile."
        ),
    },
}


def seed_scoring_and_assessments(db: Session) -> dict[str, int]:
    cfg_created = 0
    existing_cfg = db.scalar(
        select(ScoringConfigVersion).where(ScoringConfigVersion.version_number == 1)
    )
    if existing_cfg is None:
        db.add(
            ScoringConfigVersion(
                version_number=1,
                practical_assessment_weight=Decimal("30.00"),
                project_quality_weight=Decimal("25.00"),
                project_defence_weight=Decimal("20.00"),
                individual_contribution_weight=Decimal("15.00"),
                mentor_evaluation_weight=Decimal("10.00"),
                min_verified_coverage_pct=Decimal("55.00"),
                min_teaching_score=Decimal("70.00"),
                is_active=True,
            )
        )
        cfg_created = 1
        db.flush()

    asm_created = 0
    for slug, spec in SYNTHETIC_ASSESSMENTS.items():
        skill = db.scalar(select(Skill).where(Skill.slug == slug))
        if skill is None:
            continue
        exists = db.scalar(
            select(Assessment.id).where(
                Assessment.skill_id == skill.id, Assessment.version_number == 1
            )
        )
        if exists is not None:
            continue
        db.add(
            Assessment(
                skill_id=skill.id,
                version_number=1,
                title=spec["title"],
                instructions=spec["instructions"],
                questions_json=spec["questions"],
                task_prompt=spec["task_prompt"],
                is_active=True,
            )
        )
        asm_created += 1

    db.commit()
    return {"config_created": cfg_created, "assessments_created": asm_created}
