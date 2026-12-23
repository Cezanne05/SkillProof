#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${1:?Usage: ./scripts/restore.sh <backup_dir> [target_db]}"
TARGET_DB="${2:-skillproof_restore_check}"

echo "Verifying backup checksums..."
(cd "$BACKUP_DIR" && sha256sum -c SHA256SUMS)

echo "Restoring dump into database '$TARGET_DB'..."
docker compose exec -T postgres psql -U "${POSTGRES_USER:-skillproof}" -d postgres -c "DROP DATABASE IF EXISTS \"$TARGET_DB\";"
docker compose exec -T postgres psql -U "${POSTGRES_USER:-skillproof}" -d postgres -c "CREATE DATABASE \"$TARGET_DB\";"
docker compose exec -T postgres pg_restore -U "${POSTGRES_USER:-skillproof}" -d "$TARGET_DB" --no-owner --exit-on-error < "$BACKUP_DIR/skillproof.dump"

echo "Verifying row counts and ledger balance reconciliation on '$TARGET_DB'..."
docker compose exec -T postgres psql -U "${POSTGRES_USER:-skillproof}" -d "$TARGET_DB" -v ON_ERROR_STOP=1 -c "
SELECT table_name, (xpath('/row/cnt/text()', query_to_xml(format('SELECT count(*) AS cnt FROM %I.%I', table_schema, table_name), false, true, '')))[1]::text::int AS row_count
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;

SELECT count(*) AS ledger_mismatches
FROM wallets w
LEFT JOIN (SELECT wallet_id, COALESCE(SUM(delta_minutes), 0) AS sum_delta FROM ledger_transactions GROUP BY wallet_id) l
  ON l.wallet_id = w.id
WHERE w.balance_minutes <> COALESCE(l.sum_delta, 0);
"
echo "Restore verification complete."
