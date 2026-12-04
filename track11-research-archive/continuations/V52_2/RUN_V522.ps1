param([string]$WP2 = 'D:\WP2')
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference = $true
$Kit = $PSScriptRoot
$OldKit = "$WP2\kits\T11_V52_RQ3_PROTOCOL_FREEZE"
$Python = "$WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe"
$V51 = Join-Path $HOME 'Downloads\T11_V51_RQ3_BEHAVIORAL_QUALIFICATION_SAFE_RESULT_94093ad3c017.zip'
$V502 = Join-Path $HOME 'Downloads\T11_V50_2_PARENT_RECOVERY_SAFE_RESULT_b2777d06bfdf.zip'
$Diag = "$WP2\audit_results\T11_V52_1_IMAGE_DIAGNOSTIC\140be33224c3\IMAGE_DIAGNOSTIC_PRIVATE.json"
$Repo = "$WP2\research\track11-public-evidence-20261130"
$Branch = 'research/track-1-1-public-evidence-20261130'
$Base = 'd69d89f6c545b44e3b17dfb0f30f676335393274'
$Url = 'https://github.com/AhmedEhabH/dependency-aware-selective-regeneration-benchmark.git'
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY' }
if ((git -C $Repo branch --show-current) -cne $Branch) { throw 'STOP_BRANCH' }
if ((git -C $Repo remote get-url --push origin) -cne $Url) { throw 'STOP_REMOTE' }
if ((git -C $Repo rev-parse HEAD) -cne $Base) { throw 'STOP_HEAD_CHANGED' }
if (@(git -C $Repo status --porcelain).Count -ne 0) { throw 'STOP_DIRTY_REPOSITORY' }
$Remote = @(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Base) { throw 'STOP_REMOTE_HEAD' }
$RelOld = 'track11-research-archive/continuations/V52'
$RelNew = 'track11-research-archive/continuations/V52_2'
$TargetOld = Join-Path $Repo $RelOld
$TargetNew = Join-Path $Repo $RelNew
if ((Test-Path -LiteralPath $TargetOld) -or (Test-Path -LiteralPath $TargetNew)) { throw 'STOP_TARGET_EXISTS' }
$OldManifest = Join-Path $OldKit 'SHA256SUMS.txt'
if ((Get-FileHash -LiteralPath $OldManifest -Algorithm SHA256).Hash.ToLowerInvariant() -cne '3b6ccd02e49aa1182fe80e452a8f3e153ac6ad3613aacde6436cdbf906b94e89') { throw 'STOP_ORIGINAL_MANIFEST' }
foreach ($Line in Get-Content -LiteralPath $OldManifest) {
    if ($Line -notmatch '^([a-f0-9]{64})  ([A-Za-z0-9_.-]+)$') { throw 'STOP_ORIGINAL_MANIFEST_FORMAT' }
    $Hash = $Matches[1]; $File = $Matches[2]
    if ((Get-FileHash -LiteralPath (Join-Path $OldKit $File) -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Hash) { throw 'STOP_ORIGINAL_FILE_DRIFT' }
}
Write-Host '=== V52.2 SELF TESTS ===' -ForegroundColor Cyan
$EnvNames = @('V522_V51','V522_DIAG','V522_V52KIT','V52_SOURCE51','V52_SOURCE502')
$OldEnv = @{}
foreach ($N in $EnvNames) { $OldEnv[$N] = [Environment]::GetEnvironmentVariable($N,'Process') }
try {
    $env:V522_V51 = $V51; $env:V522_DIAG = $Diag; $env:V522_V52KIT = $OldKit
    $env:V52_SOURCE51 = $V51; $env:V52_SOURCE502 = $V502
    & $Python -B -S (Join-Path $OldKit 'test52.py')
    & $Python -B -S (Join-Path $Kit 'test522.py')
} finally {
    foreach ($N in $EnvNames) { [Environment]::SetEnvironmentVariable($N,$OldEnv[$N],'Process') }
}
Write-Host '=== STRICT ORIGINAL V52 ADMISSION ===' -ForegroundColor Cyan
Write-Host 'Image pulls, Docker runs, model POSTs: ZERO' -ForegroundColor Green
& $Python -B -S (Join-Path $Kit 'resume522.py') --wp2 $WP2 --v51 $V51 --v502 $V502 --diagnostic $Diag
$Out = "$WP2\audit_results\T11_V52_RQ3_PROTOCOL_FREEZE\261646dad851"
$Summary = Join-Path $Out 'V522_PUBLIC_SUMMARY.json'
$Receipt = Join-Path $Out 'ADMISSION.json'
$S = Get-Content -LiteralPath $Summary -Raw | ConvertFrom-Json
if ($S.status -cne 'V52_ORIGINAL_STRICT_ADMISSION_COMPLETE' -or $S.qualified -ne 19 -or $S.excluded -ne 1 -or $S.dispatch_authorized -ne $false -or $S.admission_receipt_sha256 -cne (Get-FileHash -LiteralPath $Receipt -Algorithm SHA256).Hash.ToLowerInvariant()) { throw 'STOP_ADMISSION_SUMMARY' }
# Only public, explicitly enumerated artifacts. Never copy private sources/logs/rosters.
if ((git -C $Repo rev-parse HEAD) -cne $Base -or @(git -C $Repo status --porcelain).Count -ne 0) { throw 'STOP_REPO_CHANGED_DURING_ADMISSION' }
$Remote = @(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Base) { throw 'STOP_REMOTE_CHANGED_DURING_ADMISSION' }
$AllowedOld = @('PROTOCOL.md','V51_SUMMARY.json','VALIDATION.txt','admit52.py','test52.py','SHA256SUMS.txt')
$AllowedNew = @('RECOVERY.md','resume522.py','test522.py','RUN_V522.ps1','VALIDATION.txt','SHA256SUMS.txt')
New-Item -ItemType Directory -Path $TargetOld | Out-Null
New-Item -ItemType Directory -Path $TargetNew | Out-Null
foreach ($File in $AllowedOld) { Copy-Item -LiteralPath (Join-Path $OldKit $File) -Destination (Join-Path $TargetOld $File) }
foreach ($File in $AllowedNew) { Copy-Item -LiteralPath (Join-Path $Kit $File) -Destination (Join-Path $TargetNew $File) }
Copy-Item -LiteralPath $Summary -Destination (Join-Path $TargetNew 'V522_PUBLIC_SUMMARY.json')
$Paths = @($AllowedOld | ForEach-Object { "$RelOld/$_" }) + @($AllowedNew | ForEach-Object { "$RelNew/$_" }) + @("$RelNew/V522_PUBLIC_SUMMARY.json")
git -C $Repo add -- $RelOld $RelNew
$Staged = @(git -C $Repo diff --cached --name-only)
if ($Staged.Count -ne $Paths.Count -or @($Staged | Where-Object { $_ -cnotin $Paths }).Count -ne 0) { throw 'STOP_STAGE_SCOPE' }
foreach ($File in $Paths) {
    if ((git -C $Repo hash-object --no-filters -- $File) -cne (git -C $Repo rev-parse ":$File")) { throw 'STOP_STAGED_BYTES' }
}
git -C $Repo commit -m 'Freeze V52 exploratory cohort and document strict image revalidation'
$Commit = git -C $Repo rev-parse HEAD
foreach ($File in $Paths) {
    if ((git -C $Repo hash-object --no-filters -- $File) -cne (git -C $Repo rev-parse "HEAD:$File")) { throw 'STOP_COMMITTED_BYTES' }
}
git -C $Repo push origin "HEAD:refs/heads/$Branch"
$Remote = @(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Commit) { throw 'STOP_REMOTE_VERIFICATION' }
Write-Host 'V52_PUBLICATION_VERIFIED=YES' -ForegroundColor Green
Write-Host "PUBLICATION_REMOTE_COMMIT=$Commit"
Write-Host 'QUALIFIED=19; EXCLUDED=1; DISPATCH_AUTHORIZED=NO; NEW_PAID_CALLS=0; MAIN_MODIFIED=NO'
