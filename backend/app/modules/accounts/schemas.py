"""Pydantic v2 request/response schemas for accounts, profile, and wallet."""

import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_email(value: str) -> str:
    cleaned = value.strip().lower()
    if len(cleaned) > 255 or not _EMAIL_RE.match(cleaned):
        raise ValueError("Enter a valid email address.")
    return cleaned


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str
    password: str = Field(min_length=10, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    display_name: str = Field(min_length=2, max_length=80)
    role: Literal["candidate", "recruiter"] = "candidate"
    age_confirmed_18_plus: bool

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("full_name", "display_name")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Must be at least 2 characters.")
        return cleaned

    @field_validator("age_confirmed_18_plus")
    @classmethod
    def must_be_18_plus(cls, value: bool) -> bool:
        if not value:
            raise ValueError("You must confirm that you are 18 years or older to register.")
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return _normalize_email(value)


class TokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=256)


class EmailOnlyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return _normalize_email(value)


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=10, max_length=128)


class GenericMessageResponse(BaseModel):
    message: str


class VerificationStatuses(BaseModel):
    """Three strictly separate verification statuses (never merged)."""

    email_verified: bool
    email_verified_at: datetime | None
    identity_review_status: Literal["not_submitted", "pending", "approved", "rejected"]
    verified_skills_count: int


class WalletSummary(BaseModel):
    balance_minutes: int
    reserved_minutes: int
    available_minutes: int
    updated_at: datetime


class UserSummaryResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    display_name: str
    roles: list[str]
    recruiter_approval_status: str
    statuses: VerificationStatuses
    wallet: WalletSummary | None = None
    csrf_token: str | None = None


class RegisterResponse(BaseModel):
    message: str
    user: UserSummaryResponse


class ProfileResponse(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    display_name: str
    roles: list[str]
    recruiter_approval_status: str
    statuses: VerificationStatuses
    headline: str | None
    bio: str | None
    location: str | None
    portfolio_url: str | None
    is_accepting_learners: bool
    preferred_teaching_mode: Literal["credits", "direct_exchange", "both"]
    show_score_on_public_credential: bool
    updated_at: datetime


class ProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=2, max_length=80)
    headline: str | None = Field(default=None, max_length=160)
    bio: str | None = Field(default=None, max_length=2000)
    location: str | None = Field(default=None, max_length=120)
    portfolio_url: str | None = Field(default=None, max_length=255)
    is_accepting_learners: bool | None = None
    preferred_teaching_mode: Literal["credits", "direct_exchange", "both"] | None = None
    show_score_on_public_credential: bool | None = None

    @field_validator("portfolio_url")
    @classmethod
    def check_url(cls, value: str | None) -> str | None:
        if value is None or value.strip() == "":
            return None
        cleaned = value.strip()
        if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
            raise ValueError("Portfolio URL must start with http:// or https://")
        return cleaned


class LedgerItemResponse(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID | None
    transfer_group_id: uuid.UUID
    idempotency_key: str
    tx_type: str
    delta_minutes: int
    reserved_delta_minutes: int
    balance_after_minutes: int
    reserved_after_minutes: int
    description: str
    created_at: datetime


class LedgerPageResponse(BaseModel):
    items: list[LedgerItemResponse]
    page: int
    page_size: int
    total: int
