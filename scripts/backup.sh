#!/usr/bin/env bash
set -euo pipefail

OUT_DIR="${1:-./backups/$(date -u +%Y%m%dT%H%M%SZ)}"
mkdir -p "$OUT_DIR"

echo "Backing up SkillProof PostgreSQL database and private storage to $OUT_DIR ..."
docker compose exec -T postgres pg_dump -U "${POSTGRES_USER:-skillproof}" -d "${POSTGRES_DB:-skillproof}" -Fc > "$OUT_DIR/skillproof.dump"
tar -czf "$OUT_DIR/storage.tar.gz" -C ./storage .
sha256sum "$OUT_DIR/skillproof.dump" "$OUT_DIR/storage.tar.gz" > "$OUT_DIR/SHA256SUMS"
echo "Backup complete."
