"""Pydantic v2 schemas for identity reviews and retention purges."""

import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class CollegeEmailSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    college_email: str = Field(min_length=5, max_length=255)

    @field_validator("college_email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not _EMAIL_RE.match(cleaned):
            raise ValueError("Enter a valid institutional email address.")
        return cleaned


class CollegeEmailConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=256)


class IdentityReviewResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    evidence_type: Literal["college_email", "institutional_document"]
    college_email: str | None
    college_email_confirmed_at: datetime | None
    document_original_name: str | None
    document_mime_type: str | None
    document_size_bytes: int | None
    document_sha256: str | None
    document_available: bool
    document_deleted_at: datetime | None
    status: Literal["pending", "approved", "rejected"]
    decision_notes: str | None
    decided_at: datetime | None
    retention_delete_after: datetime | None
    created_at: datetime
    updated_at: datetime


class AdminIdentityReviewItem(IdentityReviewResponse):
    candidate_email: str
    candidate_full_name: str
    candidate_display_name: str
    email_verified: bool


class AdminIdentityReviewPage(BaseModel):
    items: list[AdminIdentityReviewItem]
    page: int
    page_size: int
    total: int


class IdentityDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected"]
    decision_notes: str | None = Field(default=None, max_length=1000)


class PurgeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dry_run: bool = False


class PurgeResponse(BaseModel):
    dry_run: bool
    retention_days: int
    eligible_count: int
    purged_count: int
    missing_file_count: int
