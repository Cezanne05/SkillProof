"""Idempotent synthetic seed data for SkillProof development and demos.

All personas use clearly synthetic @skillproof.example addresses.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

import app.core.models  # noqa: F401
from app.core.security import hash_password, utc_now
from app.modules.accounts.models import CandidateProfile, User
from app.modules.accounts.service import ensure_wallet_with_signup_grant, grant_role
from app.modules.assessments.demo_seed import seed_phase2_snapshots
from app.modules.assessments.seed import seed_scoring_and_assessments
from app.modules.audit.service import record_audit_event
from app.modules.identity.models import IdentityReview
from app.modules.jobs.seed import seed_jobs
from app.modules.proofchain.seed import seed_skills

DEMO_PASSWORD = "SkillProof123"

SYNTHETIC_ACCOUNTS = [
    {
        "email": "admin@skillproof.example",
        "full_name": "Alex Rivera (Synthetic Admin)",
        "display_name": "Admin Rivera",
        "roles": ["admin"],
        "email_verified": True,
        "recruiter_approval_status": "not_applicable",
    },
    {
        "email": "mentor@skillproof.example",
        "full_name": "Priya Deshmukh (Synthetic Mentor)",
        "display_name": "Mentor Priya",
        "roles": ["mentor"],
        "email_verified": True,
        "recruiter_approval_status": "not_applicable",
    },
    {
        "email": "recruiter@skillproof.example",
        "full_name": "Jordan Blake (Synthetic Recruiter)",
        "display_name": "Jordan B.",
        "roles": ["recruiter"],
        "email_verified": True,
        "recruiter_approval_status": "approved",
    },
    {
        "email": "pending.recruiter@skillproof.example",
        "full_name": "Samira Rao (Synthetic Pending Recruiter)",
        "display_name": "Samira R.",
        "roles": ["recruiter"],
        "email_verified": True,
        "recruiter_approval_status": "pending",
    },
    {
        "email": "maya.patel@skillproof.example",
        "full_name": "Maya Patel (Synthetic Candidate)",
        "display_name": "Maya P.",
        "roles": ["candidate"],
        "email_verified": True,
        "recruiter_approval_status": "not_applicable",
        "headline": "Early-career full-stack developer",
    },
    {
        "email": "arjun.nair@skillproof.example",
        "full_name": "Arjun Nair (Synthetic Peer Educator)",
        "display_name": "Arjun N.",
        "roles": ["candidate"],
        "email_verified": True,
        "recruiter_approval_status": "not_applicable",
        "headline": "Database & backend engineer (SQL mentor-ready)",
    },
    {
        "email": "lina.chen@skillproof.example",
        "full_name": "Lina Chen (Synthetic Candidate)",
        "display_name": "Lina C.",
        "roles": ["candidate"],
        "email_verified": True,
        "recruiter_approval_status": "not_applicable",
        "headline": "Final-year CS student",
    },
]


def seed_accounts(db: Session) -> dict[str, int]:
    now = utc_now()
    created = 0
    skipped = 0

    for spec in SYNTHETIC_ACCOUNTS:
        existing = db.scalar(select(User).where(User.email == spec["email"]))
        if existing is not None:
            skipped += 1
            continue

        user = User(
            email=spec["email"],
            password_hash=hash_password(DEMO_PASSWORD),
            full_name=spec["full_name"],
            display_name=spec["display_name"],
            email_verified_at=now if spec["email_verified"] else None,
            age_confirmed_18_plus=True,
            age_confirmed_at=now,
            recruiter_approval_status=spec["recruiter_approval_status"],
            recruiter_approved_at=(
                now if spec["recruiter_approval_status"] == "approved" else None
            ),
            is_active=True,
        )
        db.add(user)
        db.flush()

        for role_code in spec["roles"]:
            grant_role(db, user, role_code)

        db.add(
            CandidateProfile(
                user_id=user.id,
                headline=spec.get("headline"),
            )
        )

        if "candidate" in spec["roles"]:
            ensure_wallet_with_signup_grant(db, user)

        record_audit_event(
            db,
            action="seed.user_created",
            entity_type="user",
            entity_id=user.id,
            actor_role_snapshot="seed",
            metadata={"email": spec["email"], "roles": spec["roles"]},
        )
        created += 1

    db.commit()

    # Seed synthetic identity review records idempotently for candidates.
    admin_user = db.scalar(select(User).where(User.email == "admin@skillproof.example"))
    identity_specs = [
        ("maya.patel@skillproof.example", "maya.patel@stateuniv.edu", "approved"),
        ("arjun.nair@skillproof.example", "arjun.nair@techinst.ac.in", "approved"),
        ("lina.chen@skillproof.example", "lina.chen@citycollege.edu", "pending"),
    ]
    for email, college_email, status in identity_specs:
        candidate = db.scalar(select(User).where(User.email == email))
        if candidate is None:
            continue
        existing_review = db.scalar(
            select(IdentityReview.id).where(IdentityReview.user_id == candidate.id).limit(1)
        )
        if existing_review is not None:
            continue
        review = IdentityReview(
            user_id=candidate.id,
            evidence_type="college_email",
            college_email=college_email,
            college_email_confirmed_at=now,
            status=status,
            reviewer_user_id=admin_user.id if (status == "approved" and admin_user) else None,
            decision_notes=(
                "Synthetic seed: institutional email manually verified."
                if status == "approved"
                else None
            ),
            decided_at=now if status == "approved" else None,
        )
        db.add(review)
        db.flush()
        record_audit_event(
            db,
            action=f"seed.identity_review_{status}",
            entity_type="identity_review",
            entity_id=review.id,
            actor_role_snapshot="seed",
            metadata={"target_email": email, "status": status},
        )
    db.commit()
    seed_skills(db)
    seed_scoring_and_assessments(db)
    seed_phase2_snapshots(db)
    seed_jobs(db)
    return {"created": created, "skipped": skipped}
