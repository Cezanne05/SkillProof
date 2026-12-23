"""Ed25519 credential signing, issuance, public verification, and admin revocation."""

import base64
import json
import secrets
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import utc_now
from app.modules.accounts.models import CandidateProfile, User
from app.modules.assessments.models import Evaluation, ScoringConfigVersion
from app.modules.audit.service import record_audit_event
from app.modules.credentials.models import Credential
from app.modules.proofchain.models import Skill


def _canonical_bytes(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )


def _load_private_key() -> Ed25519PrivateKey:
    priv_path = Path(get_settings().credential_signing_private_key_path)
    if not priv_path.is_file():
        raise AppError(
            status_code=500,
            code="SIGNING_KEY_MISSING",
            message="Ed25519 signing key missing. Run 'python -m app.cli generate-signing-keys'.",
        )
    key = serialization.load_pem_private_key(priv_path.read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise AppError(status_code=500, code="INVALID_SIGNING_KEY", message="Invalid key type.")
    return key


def load_public_key_pem() -> str:
    pub_path = Path(get_settings().credential_signing_public_key_path)
    if not pub_path.is_file():
        raise AppError(
            status_code=500,
            code="SIGNING_KEY_MISSING",
            message="Ed25519 public key missing. Run 'python -m app.cli generate-signing-keys'.",
        )
    return pub_path.read_text(encoding="utf-8")


def verify_signature(payload: dict[str, Any], signature_b64: str) -> bool:
    try:
        pub_pem = load_public_key_pem().encode("utf-8")
        pub_key = serialization.load_pem_public_key(pub_pem)
        if not isinstance(pub_key, Ed25519PublicKey):
            return False
        sig_bytes = base64.b64decode(signature_b64.encode("ascii"))
        pub_key.verify(sig_bytes, _canonical_bytes(payload))
        return True
    except (InvalidSignature, ValueError, Exception):
        return False


def issue_credential_for_evaluation(
    db: Session,
    *,
    evaluation: Evaluation,
    candidate: User,
    skill: Skill,
    config_version: ScoringConfigVersion,
    actor_user_id: uuid.UUID | None = None,
    issued_at: datetime | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> Credential:
    """Issue a signed public-safe credential for a verified finalized evaluation."""
    existing = db.scalar(select(Credential).where(Credential.evaluation_id == evaluation.id))
    if existing is not None:
        return existing

    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == candidate.id))
    show_score = profile.show_score_on_public_credential if profile is not None else True

    now = issued_at or utc_now()
    cred_id = uuid.uuid4()
    public_token = f"sp_cred_{secrets.token_urlsafe(18)}"

    # Zero private data inside signed payload (no email, full_name, identity docs, mentor notes).
    payload: dict[str, Any] = {
        "credential_id": str(cred_id),
        "public_token": public_token,
        "issuer": "SkillProof",
        "holder_display_name": candidate.display_name,
        "skill_slug": skill.slug,
        "skill_name": skill.name,
        "verification_status": evaluation.verification_status,
        "coverage_pct": float(evaluation.coverage_pct),
        "score": (
            float(evaluation.computed_score)
            if (show_score and evaluation.computed_score is not None)
            else None
        ),
        "scoring_config_version": config_version.version_number,
        "issued_at": now.isoformat().replace("+00:00", "Z"),
    }
    private_key = _load_private_key()
    sig_b64 = base64.b64encode(private_key.sign(_canonical_bytes(payload))).decode("ascii")

    cred = Credential(
        id=cred_id,
        public_token=public_token,
        candidate_user_id=candidate.id,
        skill_id=skill.id,
        evaluation_id=evaluation.id,
        status="active",
        payload_json=payload,
        signature_algorithm="Ed25519",
        signature_b64=sig_b64,
        issued_at=now,
    )
    db.add(cred)
    db.flush()
    record_audit_event(
        db,
        action="credential.issued",
        entity_type="credential",
        entity_id=cred.id,
        actor_user_id=actor_user_id,
        metadata={
            "skill_slug": skill.slug,
            "public_token": public_token,
            "evaluation_id": str(evaluation.id),
        },
        request_id=request_id,
        ip_address=ip_address,
    )
    return cred


def verify_public_credential(db: Session, public_token: str) -> dict[str, Any]:
    cred = db.scalar(select(Credential).where(Credential.public_token == public_token))
    if cred is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Credential not found.")

    payload = cred.payload_json or {}
    sig_ok = verify_signature(payload, cred.signature_b64)
    return {
        "public_token": cred.public_token,
        "status": cred.status,
        "signature_algorithm": cred.signature_algorithm,
        "signature_valid": sig_ok,
        "issuer": payload.get("issuer", "SkillProof"),
        "holder_display_name": payload.get("holder_display_name"),
        "skill_slug": payload.get("skill_slug"),
        "skill_name": payload.get("skill_name"),
        "score": payload.get("score"),
        "coverage_pct": payload.get("coverage_pct"),
        "verification_status": payload.get("verification_status"),
        "scoring_config_version": payload.get("scoring_config_version"),
        "issued_at": payload.get("issued_at") or cred.issued_at.isoformat(),
        "revoked_at": cred.revoked_at.isoformat() if cred.revoked_at else None,
        "revocation_reason_code": cred.revocation_reason_code,
    }


def list_my_credentials(db: Session, user_id: uuid.UUID) -> list[dict[str, Any]]:
    rows = db.execute(
        select(Credential, Skill)
        .join(Skill, Skill.id == Credential.skill_id)
        .where(Credential.candidate_user_id == user_id)
        .order_by(desc(Credential.issued_at))
    ).all()
    return [
        {
            "id": str(c.id),
            "public_token": c.public_token,
            "skill_slug": s.slug,
            "skill_name": s.name,
            "status": c.status,
            "score": c.payload_json.get("score"),
            "coverage_pct": c.payload_json.get("coverage_pct"),
            "verification_status": c.payload_json.get("verification_status"),
            "issued_at": c.issued_at.isoformat(),
            "revoked_at": c.revoked_at.isoformat() if c.revoked_at else None,
            "revocation_reason_code": c.revocation_reason_code,
        }
        for c, s in rows
    ]


def admin_list_credentials(db: Session, q: str | None = None) -> list[dict[str, Any]]:
    stmt = (
        select(Credential, Skill, User)
        .join(Skill, Skill.id == Credential.skill_id)
        .join(User, User.id == Credential.candidate_user_id)
        .order_by(desc(Credential.issued_at))
    )
    rows = db.execute(stmt).all()
    needle = (q or "").strip().lower()
    items: list[dict[str, Any]] = []
    for c, s, u in rows:
        if needle and not (
            needle in c.public_token.lower()
            or needle in u.display_name.lower()
            or needle in u.email.lower()
            or needle in s.name.lower()
        ):
            continue
        items.append(
            {
                "id": str(c.id),
                "public_token": c.public_token,
                "holder_display_name": u.display_name,
                "holder_email": u.email,
                "skill_slug": s.slug,
                "skill_name": s.name,
                "status": c.status,
                "score": c.payload_json.get("score"),
                "coverage_pct": c.payload_json.get("coverage_pct"),
                "issued_at": c.issued_at.isoformat(),
                "revoked_at": c.revoked_at.isoformat() if c.revoked_at else None,
                "revocation_reason_code": c.revocation_reason_code,
            }
        )
    return items


def admin_revoke_credential(
    db: Session,
    *,
    credential_id: uuid.UUID,
    admin_user: User,
    reason_code: str,
    notes: str | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    cred = db.scalar(select(Credential).where(Credential.id == credential_id).with_for_update())
    if cred is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Credential not found.")
    if cred.status == "revoked":
        raise AppError(
            status_code=409,
            code="CREDENTIAL_ALREADY_REVOKED",
            message="Credential has already been revoked.",
        )

    cred.status = "revoked"
    cred.revoked_at = utc_now()
    cred.revoked_by = admin_user.id
    cred.revocation_reason_code = reason_code.strip()
    cred.revocation_notes = (notes or "").strip() or None

    record_audit_event(
        db,
        action="credential.revoked",
        entity_type="credential",
        entity_id=cred.id,
        actor_user_id=admin_user.id,
        actor_role_snapshot="admin",
        metadata={
            "public_token": cred.public_token,
            "reason_code": cred.revocation_reason_code,
        },
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(cred)
    return {
        "id": str(cred.id),
        "public_token": cred.public_token,
        "status": cred.status,
        "revoked_at": cred.revoked_at.isoformat() if cred.revoked_at else None,
        "revocation_reason_code": cred.revocation_reason_code,
    }
