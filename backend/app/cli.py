"""Management CLI for SkillProof.

Commands:
  - check-config                  Validate environment settings safely (no secrets printed)
  - generate-signing-keys         Generate local Ed25519 keypair for credential signing
  - seed                          Populate idempotent synthetic demo accounts & identity reviews
  - purge-expired-identity-docs   Delete identity documents 90+ days past decision
"""

import argparse
import os
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.infra.storage import LocalPrivateStorage
from app.modules.accounts.seed import DEMO_PASSWORD, seed_accounts
from app.modules.identity.service import purge_expired_identity_documents


def cmd_check_config() -> int:
    settings = get_settings()
    print(f"app_env={settings.app_env}")
    print(f"api_prefix={settings.api_prefix}")
    print(f"storage_root={settings.private_storage_root}")
    print(f"session_cookie_secure={settings.session_cookie_secure}")
    print(f"ollama_enabled={settings.ollama_enabled}")
    print(f"identity_doc_retention_days={settings.identity_doc_retention_days}")
    return 0


def cmd_generate_signing_keys(force: bool = False) -> int:
    settings = get_settings()
    priv_path = Path(settings.credential_signing_private_key_path)
    pub_path = Path(settings.credential_signing_public_key_path)

    if (priv_path.exists() or pub_path.exists()) and not force:
        print(f"Keys already exist at {priv_path} and {pub_path}. Use --force to overwrite.")
        return 0

    priv_path.parent.mkdir(parents=True, exist_ok=True)
    pub_path.parent.mkdir(parents=True, exist_ok=True)

    private_key = Ed25519PrivateKey.generate()
    private_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    priv_path.write_bytes(private_bytes)
    pub_path.write_bytes(public_bytes)
    try:
        os.chmod(priv_path, 0o600)
    except OSError:
        pass
    print(f"Generated Ed25519 keypair: {priv_path}, {pub_path}")
    return 0


def cmd_seed() -> int:
    session_local = get_session_factory()
    with session_local() as db:
        counts = seed_accounts(db)
    print(f"Seed complete: created={counts['created']} skipped={counts['skipped']}")
    print(f"Synthetic demo password (dev only): {DEMO_PASSWORD}")
    return 0


def cmd_purge_expired_identity_docs(dry_run: bool = False) -> int:
    settings = get_settings()
    storage = LocalPrivateStorage(settings.private_storage_root)
    session_local = get_session_factory()
    with session_local() as db:
        result = purge_expired_identity_documents(db, storage=storage, dry_run=dry_run)
    print(
        f"dry_run={result.dry_run} retention_days={result.retention_days} "
        f"eligible={result.eligible_count} purged={result.purged_count} "
        f"missing={result.missing_file_count}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="SkillProof CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check-config", help="Print sanitized configuration summary.")
    gen = sub.add_parser("generate-signing-keys", help="Generate local Ed25519 keypair.")
    gen.add_argument("--force", action="store_true", help="Overwrite existing key files.")
    sub.add_parser("seed", help="Seed synthetic demo accounts idempotently.")
    purge = sub.add_parser(
        "purge-expired-identity-docs",
        help="Purge private identity documents 90+ days after review decision.",
    )
    purge.add_argument("--dry-run", action="store_true", help="Report eligible count only.")

    args = parser.parse_args(argv)
    if args.command == "check-config":
        return cmd_check_config()
    if args.command == "generate-signing-keys":
        return cmd_generate_signing_keys(force=args.force)
    if args.command == "seed":
        return cmd_seed()
    if args.command == "purge-expired-identity-docs":
        return cmd_purge_expired_identity_docs(dry_run=args.dry_run)
    return 1


if __name__ == "__main__":
    sys.exit(main())
