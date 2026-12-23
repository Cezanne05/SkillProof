"""ORM models for Wallet and append-only LedgerTransaction."""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.core.security import utc_now


class Wallet(Base):
    __tablename__ = "wallets"
    __table_args__ = (
        CheckConstraint("balance_minutes >= 0", name="ck_wallets_balance_non_negative"),
        CheckConstraint(
            "reserved_minutes >= 0 AND reserved_minutes <= balance_minutes",
            name="ck_wallets_reserved_bounds",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, unique=True
    )
    balance_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    reserved_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=text("now()"),
    )


class LedgerTransaction(Base):
    __tablename__ = "ledger_transactions"
    __table_args__ = (
        CheckConstraint(
            "tx_type IN ('signup_grant', 'reservation', 'reservation_release', "
            "'settlement_debit', 'settlement_credit', 'dispute_refund', 'dispute_payout')",
            name="ck_ledger_tx_type",
        ),
        CheckConstraint("balance_after_minutes >= 0", name="ck_ledger_balance_after_non_neg"),
        CheckConstraint(
            "reserved_after_minutes >= 0 AND reserved_after_minutes <= balance_after_minutes",
            name="ck_ledger_reserved_after_bounds",
        ),
        CheckConstraint(
            "NOT (delta_minutes = 0 AND reserved_delta_minutes = 0)",
            name="ck_ledger_non_zero_delta",
        ),
        Index("ix_ledger_wallet_created", "wallet_id", text("created_at DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    wallet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("wallets.id", ondelete="RESTRICT"), nullable=False
    )
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("learning_sessions.id", ondelete="RESTRICT"), nullable=True
    )
    transfer_group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, default=uuid.uuid4
    )
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False, unique=True)
    tx_type: Mapped[str] = mapped_column(String(32), nullable=False)
    delta_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    reserved_delta_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    balance_after_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    reserved_after_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=text("now()")
    )


class LearningSession(Base):
    __tablename__ = "learning_sessions"
    __table_args__ = (
        CheckConstraint("mode IN ('credits', 'direct_exchange')", name="ck_sessions_mode"),
        CheckConstraint(
            "duration_minutes >= 15 AND duration_minutes <= 240",
            name="ck_sessions_duration_bounds",
        ),
        CheckConstraint("learner_user_id <> educator_user_id", name="ck_sessions_distinct_users"),
        CheckConstraint(
            "(mode = 'direct_exchange' AND exchange_skill_id IS NOT NULL) OR "
            "(mode = 'credits' AND exchange_skill_id IS NULL)",
            name="ck_sessions_exchange_skill_mode",
        ),
        CheckConstraint(
            "status IN ('requested', 'accepted', 'awaiting_confirmation', "
            "'completed', 'declined', 'cancelled', 'disputed', 'resolved')",
            name="ck_sessions_status",
        ),
        Index("ix_sessions_educator_status", "educator_user_id", "status"),
        Index("ix_sessions_learner_status", "learner_user_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    mode: Mapped[str] = mapped_column(String(24), nullable=False)
    learner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    educator_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False
    )
    exchange_skill_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="RESTRICT"), nullable=True
    )
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="requested", server_default="requested"
    )
    topic_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=text("now()"),
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SessionConfirmation(Base):
    __tablename__ = "session_confirmations"
    __table_args__ = (
        UniqueConstraint("session_id", "user_id", name="uq_session_confirmations_user"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("learning_sessions.id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    confirmed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=text("now()")
    )
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)


class Dispute(Base):
    __tablename__ = "disputes"
    __table_args__ = (
        CheckConstraint("status IN ('open', 'under_review', 'resolved')", name="ck_disputes_status"),
        CheckConstraint(
            "resolution_type IS NULL OR resolution_type IN "
            "('refund_learner', 'pay_educator', 'split', 'direct_exchange_closed')",
            name="ck_disputes_resolution_type",
        ),
        CheckConstraint(
            "learner_refund_minutes IS NULL OR learner_refund_minutes >= 0",
            name="ck_disputes_refund_non_neg",
        ),
        CheckConstraint(
            "educator_payout_minutes IS NULL OR educator_payout_minutes >= 0",
            name="ck_disputes_payout_non_neg",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("learning_sessions.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    opened_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="open", server_default="open"
    )
    resolution_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    learner_refund_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    educator_payout_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    resolved_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=text("now()")
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
