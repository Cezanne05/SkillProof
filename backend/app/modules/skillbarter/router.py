"""SkillBarter router & atomic settlement service (Slices 9 & 10).

Invariants:
- Teaching eligibility: verified skill score >= active config min_teaching_score (default 70)
  AND approved identity review AND accepting learners.
- Direct exchange moves zero credits.
- Time-credit balances & deltas are integer minutes.
- Wallet row locking ALWAYS acquires locks in ascending wallet.id order (deadlock-free).
- Settlement happens ONLY after BOTH participants confirm completion; idempotent via unique
  idempotency_key on append-only ledger_transactions.
- A session NEVER modifies a candidate_skills score.
"""

import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import utc_now
from app.modules.accounts.dependencies import (
    AuthContext,
    get_current_auth,
    require_csrf,
    require_email_verified,
    require_roles,
)
from app.modules.accounts.models import CandidateProfile, User
from app.modules.accounts.service import extract_client_ip
from app.modules.assessments.models import CandidateSkill
from app.modules.assessments.service import get_active_scoring_config
from app.modules.audit.models import AuditLog
from app.modules.audit.service import record_audit_event
from app.modules.credentials.models import Credential
from app.modules.identity.service import get_latest_identity_status
from app.modules.proofchain.models import Skill
from app.modules.skillbarter.models import (
    Dispute,
    LearningSession,
    LedgerTransaction,
    SessionConfirmation,
    Wallet,
)

router = APIRouter()


class CreateSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["credits", "direct_exchange"]
    educator_user_id: uuid.UUID
    skill_id: uuid.UUID
    exchange_skill_id: uuid.UUID | None = None
    duration_minutes: int = Field(default=60, ge=15, le=240)
    scheduled_for: datetime | None = None
    topic_notes: str | None = Field(default=None, max_length=2000)


class ConfirmSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    notes: str | None = Field(default=None, max_length=500)


class OpenDisputeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=10, max_length=2000)


class ResolveDisputeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resolution_type: Literal["refund_learner", "pay_educator", "split", "direct_exchange_closed"]
    learner_refund_minutes: int | None = Field(default=None, ge=0)
    educator_payout_minutes: int | None = Field(default=None, ge=0)
    resolution_notes: str | None = Field(default=None, max_length=2000)


def _is_eligible_teacher(db: Session, user_id: uuid.UUID, skill_id: uuid.UUID) -> tuple[bool, CandidateSkill | None]:
    cfg = get_active_scoring_config(db)
    if get_latest_identity_status(db, user_id) != "approved":
        return False, None
    cs = db.scalar(
        select(CandidateSkill).where(
            CandidateSkill.user_id == user_id,
            CandidateSkill.skill_id == skill_id,
        )
    )
    if (
        cs is None
        or cs.verification_status != "verified"
        or cs.score is None
        or cs.score < cfg.min_teaching_score
    ):
        return False, cs
    # If the latest credential for that skill was revoked, block new teaching eligibility ([OPEN-07]).
    if cs.current_evaluation_id is not None:
        revoked = db.scalar(
            select(Credential.id).where(
                Credential.evaluation_id == cs.current_evaluation_id,
                Credential.status == "revoked",
            )
        )
        if revoked is not None:
            return False, cs
    return True, cs


def _lock_wallets_ordered(db: Session, user_ids: list[uuid.UUID]) -> dict[uuid.UUID, Wallet]:
    """Lock wallets in ascending wallet.id order to guarantee deadlock freedom."""
    wallets = db.scalars(select(Wallet).where(Wallet.user_id.in_(user_ids))).all()
    if len(wallets) != len(set(user_ids)):
        raise AppError(
            status_code=409,
            code="WALLET_MISSING",
            message="One or more participants do not have a time-credit wallet.",
        )
    ordered_ids = sorted(w.id for w in wallets)
    locked = db.scalars(
        select(Wallet).where(Wallet.id.in_(ordered_ids)).order_by(Wallet.id).with_for_update()
    ).all()
    return {w.user_id: w for w in locked}


def _serialize_session(db: Session, sess: LearningSession) -> dict[str, Any]:
    learner = db.get(User, sess.learner_user_id)
    educator = db.get(User, sess.educator_user_id)
    skill = db.get(Skill, sess.skill_id)
    ex_skill = db.get(Skill, sess.exchange_skill_id) if sess.exchange_skill_id else None
    confs = db.scalars(
        select(SessionConfirmation).where(SessionConfirmation.session_id == sess.id)
    ).all()
    conf_by_user = {c.user_id: c.confirmed_at.isoformat() for c in confs}
    dispute = db.scalar(select(Dispute).where(Dispute.session_id == sess.id))
    return {
        "id": str(sess.id),
        "mode": sess.mode,
        "status": sess.status,
        "learner_user_id": str(sess.learner_user_id),
        "learner_display_name": learner.display_name if learner else "Learner",
        "educator_user_id": str(sess.educator_user_id),
        "educator_display_name": educator.display_name if educator else "Educator",
        "skill_id": str(sess.skill_id),
        "skill_slug": skill.slug if skill else "",
        "skill_name": skill.name if skill else "",
        "exchange_skill_id": str(ex_skill.id) if ex_skill else None,
        "exchange_skill_name": ex_skill.name if ex_skill else None,
        "duration_minutes": sess.duration_minutes,
        "scheduled_for": sess.scheduled_for.isoformat() if sess.scheduled_for else None,
        "topic_notes": sess.topic_notes,
        "learner_confirmed_at": conf_by_user.get(sess.learner_user_id),
        "educator_confirmed_at": conf_by_user.get(sess.educator_user_id),
        "affects_score": False,
        "dispute": (
            {
                "id": str(dispute.id),
                "status": dispute.status,
                "reason": dispute.reason,
                "resolution_type": dispute.resolution_type,
            }
            if dispute
            else None
        ),
        "created_at": sess.created_at.isoformat(),
        "completed_at": sess.completed_at.isoformat() if sess.completed_at else None,
        "cancelled_at": sess.cancelled_at.isoformat() if sess.cancelled_at else None,
    }


@router.get("/educators", tags=["skillbarter"])
def search_educators(
    skill_slug: str | None = Query(default=None),
    mode: str | None = Query(default=None, pattern="^(all|credits|direct_exchange)$"),
    auth: AuthContext = Depends(require_email_verified),
    db: Session = Depends(get_db),
) -> list[dict]:
    cfg = get_active_scoring_config(db)
    stmt = (
        select(CandidateSkill, Skill, User, CandidateProfile)
        .join(Skill, Skill.id == CandidateSkill.skill_id)
        .join(User, User.id == CandidateSkill.user_id)
        .join(CandidateProfile, CandidateProfile.user_id == User.id)
        .where(
            CandidateSkill.verification_status == "verified",
            CandidateSkill.score >= cfg.min_teaching_score,
            CandidateProfile.is_accepting_learners.is_(True),
            User.is_active.is_(True),
            User.id != auth.user.id,
        )
        .order_by(desc(CandidateSkill.score))
    )
    if skill_slug:
        stmt = stmt.where(Skill.slug == skill_slug)

    rows = db.execute(stmt).all()
    items: list[dict[str, Any]] = []
    for cs, skill, user, profile in rows:
        if mode in ("credits", "direct_exchange") and profile.preferred_teaching_mode not in (
            "both",
            mode,
        ):
            continue
        if get_latest_identity_status(db, user.id) != "approved":
            continue
        if cs.current_evaluation_id is not None:
            revoked = db.scalar(
                select(Credential.id).where(
                    Credential.evaluation_id == cs.current_evaluation_id,
                    Credential.status == "revoked",
                )
            )
            if revoked is not None:
                continue
        items.append(
            {
                "educator_user_id": str(user.id),
                "display_name": user.display_name,
                "headline": profile.headline,
                "identity_review_status": "approved",
                "preferred_teaching_mode": profile.preferred_teaching_mode,
                "skill_id": str(skill.id),
                "skill_slug": skill.slug,
                "skill_name": skill.name,
                "score": float(cs.score) if cs.score is not None else None,
                "coverage_pct": float(cs.coverage_pct),
                "verification_status": cs.verification_status,
                "min_teaching_score": float(cfg.min_teaching_score),
            }
        )
    return items


@router.post("/sessions", status_code=201, tags=["skillbarter"])
def create_session(
    payload: CreateSessionRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    auth: AuthContext = Depends(require_csrf),
    _ev: AuthContext = Depends(require_email_verified),
    db: Session = Depends(get_db),
) -> dict:
    if payload.educator_user_id == auth.user.id:
        raise AppError(
            status_code=422, code="SELF_BOOKING", message="You cannot book a session with yourself."
        )
    if get_latest_identity_status(db, auth.user.id) != "approved":
        raise AppError(
            status_code=403,
            code="IDENTITY_APPROVAL_REQUIRED",
            message="Approved identity review is required to book SkillBarter sessions.",
        )

    idem = (idempotency_key or "").strip()
    if idem:
        existing_tx = db.scalar(
            select(LedgerTransaction).where(
                LedgerTransaction.idempotency_key == f"reserve:{idem}"
            )
        )
        if existing_tx is not None and existing_tx.session_id is not None:
            prior = db.get(LearningSession, existing_tx.session_id)
            if prior is not None and prior.learner_user_id == auth.user.id:
                return _serialize_session(db, prior)

    educator_ok, _ = _is_eligible_teacher(db, payload.educator_user_id, payload.skill_id)
    if not educator_ok:
        raise AppError(
            status_code=422,
            code="EDUCATOR_NOT_ELIGIBLE",
            message="Selected educator does not meet teaching eligibility for this skill.",
        )

    if payload.mode == "direct_exchange":
        if payload.exchange_skill_id is None:
            raise AppError(
                status_code=422,
                code="EXCHANGE_SKILL_REQUIRED",
                message="Direct exchange requires specifying the skill you will teach in return.",
            )
        learner_ok, _ = _is_eligible_teacher(db, auth.user.id, payload.exchange_skill_id)
        if not learner_ok:
            raise AppError(
                status_code=422,
                code="LEARNER_NOT_ELIGIBLE_TO_EXCHANGE",
                message=(
                    "To propose a direct exchange, you must meet the verified teaching threshold "
                    "(70+) in the skill you offer in return."
                ),
            )
    elif payload.exchange_skill_id is not None:
        raise AppError(
            status_code=422,
            code="EXCHANGE_SKILL_NOT_ALLOWED",
            message="Do not include exchange_skill_id for time-credit sessions.",
        )

    now = utc_now()
    sess = LearningSession(
        mode=payload.mode,
        learner_user_id=auth.user.id,
        educator_user_id=payload.educator_user_id,
        skill_id=payload.skill_id,
        exchange_skill_id=payload.exchange_skill_id,
        duration_minutes=payload.duration_minutes,
        scheduled_for=payload.scheduled_for,
        topic_notes=(payload.topic_notes or "").strip() or None,
        status="requested",
        created_at=now,
    )
    db.add(sess)
    db.flush()

    if payload.mode == "credits":
        wallets = _lock_wallets_ordered(db, [auth.user.id])
        learner_wallet = wallets[auth.user.id]
        available = learner_wallet.balance_minutes - learner_wallet.reserved_minutes
        if available < payload.duration_minutes:
            db.rollback()
            raise AppError(
                status_code=409,
                code="INSUFFICIENT_CREDITS",
                message=(
                    f"Insufficient available minutes ({available} min available, "
                    f"{payload.duration_minutes} min required)."
                ),
            )
        learner_wallet.reserved_minutes += payload.duration_minutes
        reserve_key = f"reserve:{idem}" if idem else f"session:{sess.id}:reserve"
        db.add(
            LedgerTransaction(
                wallet_id=learner_wallet.id,
                session_id=sess.id,
                transfer_group_id=uuid.uuid4(),
                idempotency_key=reserve_key,
                tx_type="reservation",
                delta_minutes=0,
                reserved_delta_minutes=payload.duration_minutes,
                balance_after_minutes=learner_wallet.balance_minutes,
                reserved_after_minutes=learner_wallet.reserved_minutes,
                description=f"Reserved {payload.duration_minutes} min for SkillBarter session",
                created_by=auth.user.id,
            )
        )

    record_audit_event(
        db,
        action="session.requested",
        entity_type="learning_session",
        entity_id=sess.id,
        actor_user_id=auth.user.id,
        metadata={"mode": sess.mode, "duration_minutes": sess.duration_minutes},
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(sess)
    return _serialize_session(db, sess)


@router.get("/sessions", tags=["skillbarter"])
def list_sessions(
    role: str | None = Query(default=None, pattern="^(all|learner|educator)$"),
    status: str | None = Query(default=None),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(LearningSession).order_by(desc(LearningSession.created_at))
    if role == "learner":
        stmt = stmt.where(LearningSession.learner_user_id == auth.user.id)
    elif role == "educator":
        stmt = stmt.where(LearningSession.educator_user_id == auth.user.id)
    else:
        stmt = stmt.where(
            (LearningSession.learner_user_id == auth.user.id)
            | (LearningSession.educator_user_id == auth.user.id)
        )
    if status and status != "all":
        stmt = stmt.where(LearningSession.status == status)
    return [_serialize_session(db, s) for s in db.scalars(stmt).all()]


@router.get("/sessions/{session_id}", tags=["skillbarter"])
def get_session(
    session_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict:
    sess = db.get(LearningSession, session_id)
    if sess is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Session not found.")
    if (
        auth.user.id not in (sess.learner_user_id, sess.educator_user_id)
        and "admin" not in auth.roles
    ):
        raise AppError(status_code=404, code="NOT_FOUND", message="Session not found.")
    return _serialize_session(db, sess)


def _release_reservation_if_needed(
    db: Session, sess: LearningSession, *, actor_id: uuid.UUID, reason: str
) -> None:
    if sess.mode != "credits":
        return
    release_key = f"session:{sess.id}:release"
    already = db.scalar(
        select(LedgerTransaction.id).where(LedgerTransaction.idempotency_key == release_key)
    )
    if already is not None:
        return
    wallets = _lock_wallets_ordered(db, [sess.learner_user_id])
    learner_wallet = wallets[sess.learner_user_id]
    learner_wallet.reserved_minutes = max(0, learner_wallet.reserved_minutes - sess.duration_minutes)
    db.add(
        LedgerTransaction(
            wallet_id=learner_wallet.id,
            session_id=sess.id,
            transfer_group_id=uuid.uuid4(),
            idempotency_key=release_key,
            tx_type="reservation_release",
            delta_minutes=0,
            reserved_delta_minutes=-sess.duration_minutes,
            balance_after_minutes=learner_wallet.balance_minutes,
            reserved_after_minutes=learner_wallet.reserved_minutes,
            description=reason,
            created_by=actor_id,
        )
    )


@router.post("/sessions/{session_id}/accept", tags=["skillbarter"])
def accept_session(
    session_id: uuid.UUID,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict:
    sess = db.scalar(
        select(LearningSession).where(LearningSession.id == session_id).with_for_update()
    )
    if sess is None or sess.educator_user_id != auth.user.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Session not found.")
    if sess.status != "requested":
        raise AppError(
            status_code=409,
            code="INVALID_SESSION_STATE",
            message=f"Cannot accept session in status '{sess.status}'.",
        )
    sess.status = "accepted"
    record_audit_event(
        db,
        action="session.accepted",
        entity_type="learning_session",
        entity_id=sess.id,
        actor_user_id=auth.user.id,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(sess)
    return _serialize_session(db, sess)


@router.post("/sessions/{session_id}/decline", tags=["skillbarter"])
def decline_session(
    session_id: uuid.UUID,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict:
    sess = db.scalar(
        select(LearningSession).where(LearningSession.id == session_id).with_for_update()
    )
    if sess is None or sess.educator_user_id != auth.user.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Session not found.")
    if sess.status == "declined":
        return _serialize_session(db, sess)
    if sess.status != "requested":
        raise AppError(
            status_code=409,
            code="INVALID_SESSION_STATE",
            message=f"Cannot decline session in status '{sess.status}'.",
        )
    _release_reservation_if_needed(
        db, sess, actor_id=auth.user.id, reason="Reservation released (session declined)"
    )
    sess.status = "declined"
    sess.cancelled_at = utc_now()
    record_audit_event(
        db,
        action="session.declined",
        entity_type="learning_session",
        entity_id=sess.id,
        actor_user_id=auth.user.id,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(sess)
    return _serialize_session(db, sess)


@router.post("/sessions/{session_id}/cancel", tags=["skillbarter"])
def cancel_session(
    session_id: uuid.UUID,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict:
    sess = db.scalar(
        select(LearningSession).where(LearningSession.id == session_id).with_for_update()
    )
    if sess is None or auth.user.id not in (sess.learner_user_id, sess.educator_user_id):
        raise AppError(status_code=404, code="NOT_FOUND", message="Session not found.")
    if sess.status == "cancelled":
        return _serialize_session(db, sess)
    if sess.status not in ("requested", "accepted"):
        raise AppError(
            status_code=409,
            code="CANNOT_CANCEL",
            message=f"Sessions in status '{sess.status}' cannot be cancelled.",
        )
    _release_reservation_if_needed(
        db, sess, actor_id=auth.user.id, reason="Reservation released (session cancelled)"
    )
    sess.status = "cancelled"
    sess.cancelled_at = utc_now()
    record_audit_event(
        db,
        action="session.cancelled",
        entity_type="learning_session",
        entity_id=sess.id,
        actor_user_id=auth.user.id,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(sess)
    return _serialize_session(db, sess)


@router.post("/sessions/{session_id}/confirm", tags=["skillbarter"])
def confirm_session_completion(
    session_id: uuid.UUID,
    payload: ConfirmSessionRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict:
    sess = db.scalar(
        select(LearningSession).where(LearningSession.id == session_id).with_for_update()
    )
    if sess is None or auth.user.id not in (sess.learner_user_id, sess.educator_user_id):
        raise AppError(status_code=404, code="NOT_FOUND", message="Session not found.")
    if sess.status == "completed":
        # Idempotent retry after already settled.
        return _serialize_session(db, sess)
    if sess.status not in ("accepted", "awaiting_confirmation"):
        raise AppError(
            status_code=409,
            code="INVALID_SESSION_STATE",
            message=f"Cannot confirm session in status '{sess.status}'.",
        )

    existing_conf = db.scalar(
        select(SessionConfirmation).where(
            SessionConfirmation.session_id == sess.id,
            SessionConfirmation.user_id == auth.user.id,
        )
    )
    if existing_conf is None:
        db.add(
            SessionConfirmation(
                session_id=sess.id,
                user_id=auth.user.id,
                notes=(payload.notes or "").strip() or None,
            )
        )
        db.flush()

    confirmed_users = set(
        db.scalars(
            select(SessionConfirmation.user_id).where(
                SessionConfirmation.session_id == sess.id
            )
        ).all()
    )
    both_confirmed = {sess.learner_user_id, sess.educator_user_id}.issubset(confirmed_users)

    if not both_confirmed:
        sess.status = "awaiting_confirmation"
        db.commit()
        db.refresh(sess)
        return _serialize_session(db, sess)

    # Atomic, idempotent settlement on dual confirmation (never alters skill scores!).
    if sess.mode == "credits":
        debit_key = f"session:{sess.id}:settle:debit"
        credit_key = f"session:{sess.id}:settle:credit"
        already_settled = db.scalar(
            select(LedgerTransaction.id).where(LedgerTransaction.idempotency_key == debit_key)
        )
        if already_settled is None:
            wallets = _lock_wallets_ordered(db, [sess.learner_user_id, sess.educator_user_id])
            learner_wallet = wallets[sess.learner_user_id]
            educator_wallet = wallets[sess.educator_user_id]
            mins = sess.duration_minutes
            if learner_wallet.reserved_minutes < mins or learner_wallet.balance_minutes < mins:
                db.rollback()
                raise AppError(
                    status_code=409,
                    code="SETTLEMENT_INTEGRITY_ERROR",
                    message="Reserved funds insufficient for settlement.",
                )
            transfer_id = uuid.uuid4()
            learner_wallet.reserved_minutes -= mins
            learner_wallet.balance_minutes -= mins
            educator_wallet.balance_minutes += mins

            db.add(
                LedgerTransaction(
                    wallet_id=learner_wallet.id,
                    session_id=sess.id,
                    transfer_group_id=transfer_id,
                    idempotency_key=debit_key,
                    tx_type="settlement_debit",
                    delta_minutes=-mins,
                    reserved_delta_minutes=-mins,
                    balance_after_minutes=learner_wallet.balance_minutes,
                    reserved_after_minutes=learner_wallet.reserved_minutes,
                    description=f"Completed SkillBarter session (-{mins} min)",
                    created_by=auth.user.id,
                )
            )
            db.add(
                LedgerTransaction(
                    wallet_id=educator_wallet.id,
                    session_id=sess.id,
                    transfer_group_id=transfer_id,
                    idempotency_key=credit_key,
                    tx_type="settlement_credit",
                    delta_minutes=mins,
                    reserved_delta_minutes=0,
                    balance_after_minutes=educator_wallet.balance_minutes,
                    reserved_after_minutes=educator_wallet.reserved_minutes,
                    description=f"Taught SkillBarter session (+{mins} min)",
                    created_by=auth.user.id,
                )
            )

    sess.status = "completed"
    sess.completed_at = utc_now()
    record_audit_event(
        db,
        action="session.completed_settled",
        entity_type="learning_session",
        entity_id=sess.id,
        actor_user_id=auth.user.id,
        metadata={"mode": sess.mode, "duration_minutes": sess.duration_minutes},
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(sess)
    return _serialize_session(db, sess)


@router.post("/sessions/{session_id}/disputes", status_code=201, tags=["skillbarter"])
def open_dispute(
    session_id: uuid.UUID,
    payload: OpenDisputeRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict:
    sess = db.scalar(
        select(LearningSession).where(LearningSession.id == session_id).with_for_update()
    )
    if sess is None or auth.user.id not in (sess.learner_user_id, sess.educator_user_id):
        raise AppError(status_code=404, code="NOT_FOUND", message="Session not found.")
    if sess.status not in ("accepted", "awaiting_confirmation"):
        raise AppError(
            status_code=409,
            code="CANNOT_DISPUTE",
            message=f"Cannot dispute session in status '{sess.status}'.",
        )
    existing = db.scalar(select(Dispute).where(Dispute.session_id == sess.id))
    if existing is not None:
        raise AppError(
            status_code=409, code="DISPUTE_EXISTS", message="A dispute is already open."
        )
    dispute = Dispute(
        session_id=sess.id,
        opened_by_user_id=auth.user.id,
        reason=payload.reason.strip(),
        status="open",
    )
    db.add(dispute)
    sess.status = "disputed"
    db.flush()
    record_audit_event(
        db,
        action="dispute.opened",
        entity_type="dispute",
        entity_id=dispute.id,
        actor_user_id=auth.user.id,
        metadata={"session_id": str(sess.id)},
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return {"id": str(dispute.id), "status": dispute.status, "session_status": sess.status}


@router.get("/admin/disputes", tags=["admin"])
def admin_list_disputes(
    _admin: AuthContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    disputes = db.scalars(select(Dispute).order_by(desc(Dispute.created_at))).all()
    out: list[dict[str, Any]] = []
    for d in disputes:
        sess = db.get(LearningSession, d.session_id)
        opener = db.get(User, d.opened_by_user_id)
        out.append(
            {
                "id": str(d.id),
                "session_id": str(d.session_id),
                "session_mode": sess.mode if sess else None,
                "duration_minutes": sess.duration_minutes if sess else None,
                "opened_by_display_name": opener.display_name if opener else "User",
                "reason": d.reason,
                "status": d.status,
                "resolution_type": d.resolution_type,
                "learner_refund_minutes": d.learner_refund_minutes,
                "educator_payout_minutes": d.educator_payout_minutes,
                "resolution_notes": d.resolution_notes,
                "created_at": d.created_at.isoformat(),
                "resolved_at": d.resolved_at.isoformat() if d.resolved_at else None,
            }
        )
    return out


@router.post("/admin/disputes/{dispute_id}/resolve", tags=["admin"])
def admin_resolve_dispute(
    dispute_id: uuid.UUID,
    payload: ResolveDisputeRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    _admin: AuthContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict:
    dispute = db.scalar(select(Dispute).where(Dispute.id == dispute_id).with_for_update())
    if dispute is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Dispute not found.")
    if dispute.status == "resolved":
        return {"id": str(dispute.id), "status": dispute.status}

    sess = db.scalar(
        select(LearningSession).where(LearningSession.id == dispute.session_id).with_for_update()
    )
    assert sess is not None

    refund = 0
    payout = 0
    if sess.mode == "credits":
        mins = sess.duration_minutes
        if payload.resolution_type == "refund_learner":
            refund, payout = mins, 0
        elif payload.resolution_type == "pay_educator":
            refund, payout = 0, mins
        elif payload.resolution_type == "split":
            r = payload.learner_refund_minutes or 0
            p = payload.educator_payout_minutes or 0
            if r + p != mins:
                raise AppError(
                    status_code=422,
                    code="INVALID_SPLIT_AMOUNT",
                    message=f"Split amounts ({r} + {p}) must sum to reserved duration ({mins} min).",
                )
            refund, payout = r, p
        else:
            raise AppError(
                status_code=422,
                code="INVALID_RESOLUTION",
                message="Credit sessions require refund_learner, pay_educator, or split.",
            )

        wallets = _lock_wallets_ordered(db, [sess.learner_user_id, sess.educator_user_id])
        lw = wallets[sess.learner_user_id]
        ew = wallets[sess.educator_user_id]
        tg = uuid.uuid4()
        if refund > 0:
            lw.reserved_minutes -= refund
            db.add(
                LedgerTransaction(
                    wallet_id=lw.id,
                    session_id=sess.id,
                    transfer_group_id=tg,
                    idempotency_key=f"dispute:{dispute.id}:refund",
                    tx_type="dispute_refund",
                    delta_minutes=0,
                    reserved_delta_minutes=-refund,
                    balance_after_minutes=lw.balance_minutes,
                    reserved_after_minutes=lw.reserved_minutes,
                    description=f"Dispute refund released ({refund} min)",
                    created_by=auth.user.id,
                )
            )
        if payout > 0:
            lw.reserved_minutes -= payout
            lw.balance_minutes -= payout
            ew.balance_minutes += payout
            db.add(
                LedgerTransaction(
                    wallet_id=lw.id,
                    session_id=sess.id,
                    transfer_group_id=tg,
                    idempotency_key=f"dispute:{dispute.id}:payout_debit",
                    tx_type="dispute_payout",
                    delta_minutes=-payout,
                    reserved_delta_minutes=-payout,
                    balance_after_minutes=lw.balance_minutes,
                    reserved_after_minutes=lw.reserved_minutes,
                    description=f"Dispute payout debit ({payout} min)",
                    created_by=auth.user.id,
                )
            )
            db.add(
                LedgerTransaction(
                    wallet_id=ew.id,
                    session_id=sess.id,
                    transfer_group_id=tg,
                    idempotency_key=f"dispute:{dispute.id}:payout_credit",
                    tx_type="dispute_payout",
                    delta_minutes=payout,
                    reserved_delta_minutes=0,
                    balance_after_minutes=ew.balance_minutes,
                    reserved_after_minutes=ew.reserved_minutes,
                    description=f"Dispute payout credit ({payout} min)",
                    created_by=auth.user.id,
                )
            )

    dispute.status = "resolved"
    dispute.resolution_type = payload.resolution_type
    dispute.learner_refund_minutes = refund
    dispute.educator_payout_minutes = payout
    dispute.resolved_by_admin_id = auth.user.id
    dispute.resolution_notes = (payload.resolution_notes or "").strip() or None
    dispute.resolved_at = utc_now()
    sess.status = "resolved"

    record_audit_event(
        db,
        action="dispute.resolved",
        entity_type="dispute",
        entity_id=dispute.id,
        actor_user_id=auth.user.id,
        actor_role_snapshot="admin",
        metadata={
            "resolution_type": payload.resolution_type,
            "learner_refund_minutes": refund,
            "educator_payout_minutes": payout,
        },
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return {
        "id": str(dispute.id),
        "status": dispute.status,
        "resolution_type": dispute.resolution_type,
        "learner_refund_minutes": refund,
        "educator_payout_minutes": payout,
    }


@router.get("/admin/audit-logs", tags=["admin"])
def admin_list_audit_logs(
    action: str | None = Query(default=None, max_length=80),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    _admin: AuthContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict:
    from sqlalchemy import func

    stmt = select(AuditLog)
    count_stmt = select(func.count(AuditLog.id))
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action.strip()}%"))
        count_stmt = count_stmt.where(AuditLog.action.ilike(f"%{action.strip()}%"))
    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        stmt.order_by(desc(AuditLog.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [
            {
                "id": str(r.id),
                "action": r.action,
                "entity_type": r.entity_type,
                "entity_id": str(r.entity_id) if r.entity_id else None,
                "actor_user_id": str(r.actor_user_id) if r.actor_user_id else None,
                "actor_role_snapshot": r.actor_role_snapshot,
                "metadata_json": r.metadata_json,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
        "page": page,
        "page_size": page_size,
        "total": total,
    }
