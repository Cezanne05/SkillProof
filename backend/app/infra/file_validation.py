"""File validation: filename sanitization, extension + magic-byte checks, and bounded reads."""

import os
import re
from dataclasses import dataclass

from fastapi import UploadFile

from app.core.errors import AppError

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._\- ]+")

# Magic-byte signatures for strict allow-list validation.
_PDF_MAGIC = b"%PDF-"
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_JPEG_MAGIC = b"\xff\xd8\xff"
_RIFF_MAGIC = b"RIFF"
_WEBP_MAGIC = b"WEBP"
_ZIP_MAGICS = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")

IDENTITY_DOC_ALLOWED_EXTS: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}

EVIDENCE_ALLOWED_EXTS: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".csv": "text/csv",
    ".json": "application/json",
    ".zip": "application/zip",
}

_TEXT_EXTS = {".txt", ".md", ".csv", ".json"}


@dataclass(frozen=True)
class ValidatedUpload:
    original_filename: str
    extension: str
    mime_type: str
    data: bytes


def sanitize_filename(raw_name: str | None) -> str:
    if not raw_name:
        raise AppError(
            status_code=400,
            code="INVALID_FILENAME",
            message="Uploaded file must have a valid filename.",
        )
    base = os.path.basename(raw_name.replace("\\", "/")).strip()
    base = _SAFE_NAME_RE.sub("_", base).strip(". ")
    if not base:
        raise AppError(
            status_code=400,
            code="INVALID_FILENAME",
            message="Uploaded file must have a valid filename.",
        )
    if len(base) > 200:
        stem, ext = os.path.splitext(base)
        base = f"{stem[: 200 - len(ext)]}{ext}"
    return base


def _matches_magic(ext: str, header: bytes, data: bytes) -> bool:
    if ext == ".pdf":
        return header.startswith(_PDF_MAGIC)
    if ext == ".png":
        return header.startswith(_PNG_MAGIC)
    if ext in (".jpg", ".jpeg"):
        return header.startswith(_JPEG_MAGIC)
    if ext == ".webp":
        return len(header) >= 12 and header[:4] == _RIFF_MAGIC and header[8:12] == _WEBP_MAGIC
    if ext == ".zip":
        return any(header.startswith(sig) for sig in _ZIP_MAGICS)
    if ext in _TEXT_EXTS:
        # Reject binary blobs / null bytes disguised as text.
        sample = data[:4096]
        if b"\x00" in sample:
            return False
        try:
            sample.decode("utf-8")
        except UnicodeDecodeError:
            return False
        return True
    return False


def validate_upload_bytes(
    *,
    filename: str | None,
    data: bytes,
    allowed_exts: dict[str, str],
    max_bytes: int,
    label: str,
) -> ValidatedUpload:
    if len(data) == 0:
        raise AppError(
            status_code=400,
            code="EMPTY_FILE",
            message=f"The uploaded {label} file is empty.",
        )
    if len(data) > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise AppError(
            status_code=413,
            code="FILE_TOO_LARGE",
            message=f"The uploaded {label} exceeds the {max_mb} MB limit.",
            details={"max_bytes": max_bytes},
        )

    safe_name = sanitize_filename(filename)
    _, raw_ext = os.path.splitext(safe_name)
    ext = raw_ext.lower()
    if ext not in allowed_exts:
        raise AppError(
            status_code=415,
            code="UNSUPPORTED_MEDIA_TYPE",
            message=(
                f"File type '{ext or 'none'}' is not allowed for {label}. "
                f"Allowed: {', '.join(sorted(allowed_exts))}."
            ),
        )

    header = data[:16]
    if not _matches_magic(ext, header, data):
        raise AppError(
            status_code=415,
            code="INVALID_FILE_CONTENT",
            message=(
                f"The content of '{safe_name}' does not match its declared "
                f"file type ({ext})."
            ),
        )

    return ValidatedUpload(
        original_filename=safe_name,
        extension=ext,
        mime_type=allowed_exts[ext],
        data=data,
    )


async def read_upload_bounded(
    upload: UploadFile,
    *,
    max_bytes: int,
    allowed_exts: dict[str, str],
    label: str,
) -> ValidatedUpload:
    """Stream-read an UploadFile up to max_bytes + 1 so oversized uploads fail fast."""
    chunks: list[bytes] = []
    total = 0
    chunk_size = 65536
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            max_mb = max_bytes // (1024 * 1024)
            raise AppError(
                status_code=413,
                code="FILE_TOO_LARGE",
                message=f"The uploaded {label} exceeds the {max_mb} MB limit.",
                details={"max_bytes": max_bytes},
            )
        chunks.append(chunk)

    return validate_upload_bytes(
        filename=upload.filename,
        data=b"".join(chunks),
        allowed_exts=allowed_exts,
        max_bytes=max_bytes,
        label=label,
    )
