"""Credentials API endpoints (public check, key export, candidate list, admin revoke)."""

import uuid

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.rate_limit import RateLimitRule, enforce_rate_limit
from app.modules.accounts.dependencies import (
    AuthContext,
    get_current_auth,
    require_csrf,
    require_roles,
)
from app.modules.accounts.service import extract_client_ip, extract_rate_limit_ip
from app.modules.credentials.service import (
    admin_list_credentials,
    admin_revoke_credential,
    list_my_credentials,
    load_public_key_pem,
    verify_public_credential,
)

router = APIRouter()

PUBLIC_CRED_VERIFY_LIMIT = RateLimitRule("cred_verify", max_hits=60, window_seconds=60)


class RevokeCredentialRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason_code: str = Field(min_length=3, max_length=48)
    notes: str | None = Field(default=None, max_length=1000)


@router.get("/credentials/public-key", tags=["credentials"])
def get_public_key() -> dict[str, str]:
    return {"algorithm": "Ed25519", "public_key_pem": load_public_key_pem()}


@router.get("/credentials/me", tags=["credentials"])
def get_my_credentials(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> list[dict]:
    return list_my_credentials(db, auth.user.id)


@router.get("/credentials/verify/{public_token}", tags=["credentials"])
def get_verify_credential(
    public_token: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    enforce_rate_limit(
        db, rule=PUBLIC_CRED_VERIFY_LIMIT, ip_address=extract_rate_limit_ip(request)
    )
    return verify_public_credential(db, public_token)


@router.get("/admin/credentials", tags=["admin"])
def get_admin_credentials(
    q: str | None = Query(default=None, max_length=120),
    _admin: AuthContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    return admin_list_credentials(db, q=q)


@router.post("/admin/credentials/{credential_id}/revoke", tags=["admin"])
def post_revoke_credential(
    credential_id: uuid.UUID,
    payload: RevokeCredentialRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    _admin: AuthContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict:
    return admin_revoke_credential(
        db,
        credential_id=credential_id,
        admin_user=auth.user,
        reason_code=payload.reason_code,
        notes=payload.notes,
        request_id=getattr(request.state, "request_id", None),
        ip_address=extract_client_ip(request),
    )
