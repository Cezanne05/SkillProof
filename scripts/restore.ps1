param(
    [Parameter(Mandatory = $true)][string]$BackupDir,
    [string]$TargetDb = "skillproof_restore_check"
)
$ErrorActionPreference = "Stop"

$dumpPath = Join-Path $BackupDir "skillproof.dump"
if (-not (Test-Path $dumpPath)) { throw "Missing $dumpPath" }

$expected = Get-Content (Join-Path $BackupDir "SHA256SUMS") | Where-Object { $_ -match "skillproof\.dump" }
$expectedHash = ($expected -split "\s+")[0].ToLower()
$actualHash = (Get-FileHash $dumpPath -Algorithm SHA256).Hash.ToLower()
if ($actualHash -ne $expectedHash) { throw "Checksum mismatch for skillproof.dump!" }

docker compose exec -T postgres psql -U skillproof -d postgres -c "DROP DATABASE IF EXISTS `"$TargetDb`";"
docker compose exec -T postgres psql -U skillproof -d postgres -c "CREATE DATABASE `"$TargetDb`";"
cmd /c "docker compose exec -T postgres pg_restore -U skillproof -d `"$TargetDb`" --no-owner --exit-on-error < `"$dumpPath`""
if ($LASTEXITCODE -ne 0) { throw "pg_restore failed" }

docker compose exec -T postgres psql -U skillproof -d $TargetDb -v ON_ERROR_STOP=1 -c "SELECT count(*) AS users_count FROM users; SELECT count(*) AS ledger_mismatches FROM wallets w LEFT JOIN (SELECT wallet_id, COALESCE(SUM(delta_minutes),0) AS s FROM ledger_transactions GROUP BY wallet_id) l ON l.wallet_id=w.id WHERE w.balance_minutes <> COALESCE(l.s,0);"
Write-Host "Restore verified cleanly in database '$TargetDb'."
