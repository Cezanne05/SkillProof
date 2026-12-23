"""Application settings loaded from environment variables / .env."""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = "development"
    app_name: str = "SkillProof API"
    api_prefix: str = "/api/v1"
    frontend_origin: str = "http://localhost:3000"

    database_url: str = (
        "postgresql+psycopg://skillproof:change_me_dev_only@localhost:5432/skillproof"
    )
    test_database_url: str = (
        "postgresql+psycopg://skillproof:change_me_dev_only@localhost:5432/skillproof_test"
    )

    session_cookie_name: str = "sp_session"
    session_cookie_secure: bool = True
    session_ttl_hours: int = 24
    auth_verify_token_ttl_hours: int = 24
    auth_reset_token_ttl_min: int = 30

    private_storage_root: Path = Path("../storage")
    max_evidence_upload_bytes: int = 20 * 1024 * 1024  # 20 MB
    max_identity_doc_bytes: int = 10 * 1024 * 1024  # 10 MB

    college_email_domains: str = ".edu,.ac.in,.edu.in,.ac.uk"
    identity_doc_retention_days: int = 90

    credential_signing_private_key_path: Path = Path("../keys/ed25519_private.pem")
    credential_signing_public_key_path: Path = Path("../keys/ed25519_public.pem")

    email_backend: str = "console"
    new_user_signup_minutes: int = 120

    ollama_enabled: bool = False
    ollama_base_url: str = "http://ollama:11434"
    ollama_model: str = "llama3.2:3b"
    ollama_timeout_seconds: float = 15.0

    @field_validator("app_env")
    @classmethod
    def validate_app_env(cls, value: str) -> str:
        allowed = {"development", "test", "production"}
        normalized = value.strip().lower()
        if normalized not in allowed:
            raise ValueError(f"APP_ENV must be one of {sorted(allowed)}")
        return normalized

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def allowed_college_domains(self) -> tuple[str, ...]:
        return tuple(
            part.strip().lower() for part in self.college_email_domains.split(",") if part.strip()
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
