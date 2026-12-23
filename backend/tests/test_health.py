"""Slice 1 tests: health, readiness, error envelope, headers, storage, and CLI keygen."""

import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.cli import main as cli_main
from app.core.config import get_settings
from app.infra.storage import LocalPrivateStorage, StorageError
from app.modules.health import router as health_router


def test_health_endpoint_and_security_headers(client: TestClient) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": "skillproof-api"}
    assert resp.headers["X-Request-ID"].startswith("req_")
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["Cache-Control"] == "no-store"


def test_not_found_uses_standard_error_envelope(client: TestClient) -> None:
    resp = client.get("/api/v1/does-not-exist", headers={"X-Request-ID": "req_custom_123"})
    assert resp.status_code == 404
    body = resp.json()
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["error"]["request_id"] == "req_custom_123"
    assert resp.headers["X-Request-ID"] == "req_custom_123"


def test_ready_reports_ready_when_db_and_storage_ok_and_ollama_disabled(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(health_router, "check_db_connection", lambda _url=None: (True, None))
    resp = client.get("/api/v1/ready")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ready"
    assert body["database"]["status"] == "ok"
    assert body["storage"]["status"] == "ok"
    assert body["ollama"]["status"] == "disabled"


def test_ready_returns_503_when_database_unavailable(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        health_router, "check_db_connection", lambda _url=None: (False, "OperationalError")
    )
    resp = client.get("/api/v1/ready")
    assert resp.status_code == 503
    body = resp.json()
    assert body["status"] == "degraded"
    assert body["database"]["status"] == "error"
    assert body["database"]["detail"] == "OperationalError"


def test_ready_stays_ready_when_ollama_offline(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OLLAMA_ENABLED", "true")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:1")
    get_settings.cache_clear()
    monkeypatch.setattr(health_router, "check_db_connection", lambda _url=None: (True, None))
    resp = client.get("/api/v1/ready")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ready"
    assert body["ollama"]["status"] == "offline"


def test_local_private_storage_roundtrip_and_hash(tmp_path: Path) -> None:
    storage = LocalPrivateStorage(tmp_path / "private_store")
    payload = b"SkillProof evidence sample bytes"
    key, sha = storage.put_bytes(namespace="evidence", data=payload, suffix=".txt")

    assert key.startswith("evidence/")
    assert sha == hashlib.sha256(payload).hexdigest()
    assert storage.read_bytes(key) == payload
    assert storage.compute_sha256(key) == sha

    # Simulate file tampering on disk and verify hash mismatch is detected
    disk_file = tmp_path / "private_store" / key
    disk_file.write_bytes(b"TAMPERED")
    assert storage.compute_sha256(key) != sha

    assert storage.delete(key) is True
    assert storage.delete(key) is False


@pytest.mark.parametrize(
    "bad_key",
    [
        "",
        "/etc/passwd",
        "evidence/../identity_docs/secret.pdf",
        "evidence/../../outside.txt",
        "unknown/file.bin",
        "evidence\\file.bin",
        "evidence/sub/file.bin",
    ],
)
def test_local_private_storage_blocks_path_traversal(tmp_path: Path, bad_key: str) -> None:
    storage = LocalPrivateStorage(tmp_path / "private_store")
    with pytest.raises(StorageError):
        storage.read_bytes(bad_key)


def test_cli_generate_signing_keys_idempotent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    priv = tmp_path / "keys" / "priv.pem"
    pub = tmp_path / "keys" / "pub.pem"
    monkeypatch.setenv("CREDENTIAL_SIGNING_PRIVATE_KEY_PATH", str(priv))
    monkeypatch.setenv("CREDENTIAL_SIGNING_PUBLIC_KEY_PATH", str(pub))
    get_settings.cache_clear()

    assert cli_main(["generate-signing-keys"]) == 0
    first_priv = priv.read_bytes()
    assert b"BEGIN PRIVATE KEY" in first_priv
    assert b"BEGIN PUBLIC KEY" in pub.read_bytes()

    # Second run without --force preserves existing keypair
    assert cli_main(["generate-signing-keys"]) == 0
    assert priv.read_bytes() == first_priv
    get_settings.cache_clear()
