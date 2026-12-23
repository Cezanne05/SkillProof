"""Pydantic v2 schemas for skills, projects, immutable evidence versions, and integrity checks."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ProjectStatus = Literal[
    "draft", "submitted", "under_review", "revision_requested", "approved", "rejected"
]


def _validate_http_url(value: str | None) -> str | None:
    if value is None or value.strip() == "":
        return None
    cleaned = value.strip()
    if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
        raise ValueError("URL must start with http:// or https://")
    if len(cleaned) > 255:
        raise ValueError("URL must be 255 characters or fewer.")
    return cleaned


class SkillResponse(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    category: str
    description: str


class ProjectCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=10, max_length=4000)
    individual_contribution: str = Field(min_length=10, max_length=4000)
    skill_ids: list[uuid.UUID] = Field(min_length=1, max_length=6)
    repo_url: str | None = None
    demo_url: str | None = None

    @field_validator("title", "description", "individual_contribution")
    @classmethod
    def trim_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("repo_url", "demo_url")
    @classmethod
    def check_urls(cls, value: str | None) -> str | None:
        return _validate_http_url(value)


class ProjectUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=3, max_length=160)
    description: str | None = Field(default=None, min_length=10, max_length=4000)
    individual_contribution: str | None = Field(default=None, min_length=10, max_length=4000)
    skill_ids: list[uuid.UUID] | None = Field(default=None, min_length=1, max_length=6)
    repo_url: str | None = None
    demo_url: str | None = None

    @field_validator("repo_url", "demo_url")
    @classmethod
    def check_urls(cls, value: str | None) -> str | None:
        return _validate_http_url(value)


class EvidenceVersionResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    version_number: int
    original_filename: str
    mime_type: str
    file_size_bytes: int
    sha256_hash: str
    change_note: str | None
    uploaded_by: uuid.UUID
    created_at: datetime
    hash_disclaimer: str = (
        "SHA-256 hash detects file changes after upload and does not prove authorship."
    )


class MentorAssignmentSummary(BaseModel):
    id: uuid.UUID
    mentor_user_id: uuid.UUID
    mentor_display_name: str
    status: str
    assigned_at: datetime


class ProjectSummaryResponse(BaseModel):
    id: uuid.UUID
    candidate_user_id: uuid.UUID
    title: str
    status: ProjectStatus
    latest_version_number: int
    skills: list[SkillResponse]
    submitted_at: datetime | None
    updated_at: datetime
    created_at: datetime


class ProjectDetailResponse(ProjectSummaryResponse):
    description: str
    individual_contribution: str
    repo_url: str | None
    demo_url: str | None
    decided_at: datetime | None
    evidence_versions: list[EvidenceVersionResponse]
    assignment: MentorAssignmentSummary | None = None


class IntegrityCheckResponse(BaseModel):
    version_id: uuid.UUID
    version_number: int
    matches: bool
    file_missing: bool
    expected_sha256: str
    computed_sha256: str | None
    checked_at: datetime
    disclaimer: str = (
        "SHA-256 hash detects file changes after upload and does not prove authorship."
    )
