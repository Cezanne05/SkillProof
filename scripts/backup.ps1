param(
    [string]$OutDir = ".\backups\$(Get-Date -Format 'yyyyMMddTHHmmssZ')"
)
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

Write-Host "Backing up SkillProof PostgreSQL database to $OutDir ..."
cmd /c "docker compose exec -T postgres pg_dump -U skillproof -d skillproof -Fc > `"$OutDir\skillproof.dump`""
if ($LASTEXITCODE -ne 0) { throw "pg_dump failed" }

Compress-Archive -Path ".\storage\*" -DestinationPath "$OutDir\storage.zip" -Force
$dumpHash = (Get-FileHash "$OutDir\skillproof.dump" -Algorithm SHA256).Hash.ToLower()
$zipHash = (Get-FileHash "$OutDir\storage.zip" -Algorithm SHA256).Hash.ToLower()
"$dumpHash  skillproof.dump`n$zipHash  storage.zip" | Set-Content "$OutDir\SHA256SUMS"
Write-Host "Backup complete: $OutDir"
