"""Private file storage interface and local filesystem implementation.

Files are always written outside the web root using opaque relative object keys.
Path traversal attempts are rejected before touching the filesystem.
"""

import hashlib
import os
import tempfile
import uuid
from pathlib import Path
from typing import Protocol


class StorageError(RuntimeError):
    """Raised when storage operations fail or violate safety invariants."""


class StorageBackend(Protocol):
    def check_writable(self) -> tuple[bool, str | None]: ...

    def put_bytes(self, *, namespace: str, data: bytes, suffix: str = ".bin") -> tuple[str, str]:
        """Store bytes and return (object_key, sha256_hex)."""
        ...

    def read_bytes(self, object_key: str) -> bytes: ...

    def compute_sha256(self, object_key: str) -> str: ...

    def delete(self, object_key: str) -> bool: ...


_ALLOWED_NAMESPACES = {"evidence", "identity_docs", "assessment_tasks"}


class LocalPrivateStorage:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def _resolve_key(self, object_key: str) -> Path:
        if not object_key or "\\" in object_key or object_key.startswith("/"):
            raise StorageError("Invalid storage object key.")
        parts = object_key.split("/")
        if len(parts) != 2 or parts[0] not in _ALLOWED_NAMESPACES or ".." in parts:
            raise StorageError("Storage object key must be '<namespace>/<filename>'.")
        candidate = (self.root / parts[0] / parts[1]).resolve()
        expected_parent = (self.root / parts[0]).resolve()
        if candidate.parent != expected_parent or not str(candidate).startswith(str(self.root)):
            raise StorageError("Storage path escapes configured root.")
        return candidate

    def ensure_dirs(self) -> None:
        for namespace in _ALLOWED_NAMESPACES:
            (self.root / namespace).mkdir(parents=True, exist_ok=True)

    def check_writable(self) -> tuple[bool, str | None]:
        try:
            self.ensure_dirs()
            probe = self.root / f".probe_{uuid.uuid4().hex}"
            probe.write_bytes(b"ok")
            probe.unlink(missing_ok=True)
            return True, None
        except Exception as exc:  # pragma: no cover - environment failure label
            return False, exc.__class__.__name__

    def put_bytes(self, *, namespace: str, data: bytes, suffix: str = ".bin") -> tuple[str, str]:
        if namespace not in _ALLOWED_NAMESPACES:
            raise StorageError(f"Unsupported storage namespace: {namespace}")
        if not suffix.startswith(".") or "/" in suffix or "\\" in suffix or ".." in suffix:
            raise StorageError("Invalid storage file suffix.")

        self.ensure_dirs()
        filename = f"{uuid.uuid4().hex}{suffix}"
        object_key = f"{namespace}/{filename}"
        target = self._resolve_key(object_key)
        sha256_hex = hashlib.sha256(data).hexdigest()

        fd, tmp_name = tempfile.mkstemp(prefix=".upload_", dir=str(target.parent))
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, target)
        except Exception:
            Path(tmp_name).unlink(missing_ok=True)
            raise

        return object_key, sha256_hex

    def read_bytes(self, object_key: str) -> bytes:
        target = self._resolve_key(object_key)
        if not target.is_file():
            raise FileNotFoundError("Stored object not found.")
        return target.read_bytes()

    def compute_sha256(self, object_key: str) -> str:
        target = self._resolve_key(object_key)
        if not target.is_file():
            raise FileNotFoundError("Stored object not found.")
        digest = hashlib.sha256()
        with target.open("rb") as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def delete(self, object_key: str) -> bool:
        target = self._resolve_key(object_key)
        if not target.exists():
            return False
        target.unlink()
        return True
