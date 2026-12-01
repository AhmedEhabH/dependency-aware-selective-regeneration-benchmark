param([string]$WP2 = 'D:\WP2')
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference = $true
$Kit = $PSScriptRoot
$Repo = "$WP2\research\track11-public-evidence-20261130"
$Branch = 'research/track-1-1-public-evidence-20261130'
$Base = '933732d875b3fff6f00cded67b6cf6e1de698c7b'
$Url = 'https://github.com/AhmedEhabH/dependency-aware-selective-regeneration-benchmark.git'
$Python = "$WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe"
$Source = Join-Path $HOME 'Downloads\T11_V50_2_PARENT_RECOVERY_SAFE_RESULT_b2777d06bfdf.zip'
$SourcePin = '9c08c04b3c426a4eb7c7b03aa00aebd91693b365feb3aea9c2dfb2399174f8c8'
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY' }
if ((Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash.ToLowerInvariant() -cne $SourcePin) { throw 'STOP_SOURCE_HASH' }
$Old = $env:V51_TEST_SOURCE
try {
    $env:V51_TEST_SOURCE = $Source
    & $Python -B -S (Join-Path $Kit 'test51.py')
} finally { $env:V51_TEST_SOURCE = $Old }
if ((git -C $Repo branch --show-current) -cne $Branch) { throw 'STOP_BRANCH' }
if ((git -C $Repo remote get-url --push origin) -cne $Url) { throw 'STOP_REMOTE' }
if (@(git -C $Repo status --porcelain).Count -ne 0) { throw 'STOP_DIRTY_REPOSITORY' }
$Head = git -C $Repo rev-parse HEAD
$Remote = @(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head) { throw 'STOP_REMOTE_HEAD' }
$Relative = 'track11-research-archive/continuations/V51'
$Target = Join-Path $Repo $Relative
$Allowed = @('PROTOCOL.md','V502_SUMMARY.json','VALIDATION.txt','qualify51.py','test51.py','evaluate.sh','grade22.py','measure41.sh','telemetry36.py','RUN_V51.ps1','SHA256SUMS.txt')
$Paths = @($Allowed | ForEach-Object { "$Relative/$_" })
if ($Head -ceq $Base) {
    if (Test-Path -LiteralPath $Target) { throw 'STOP_TARGET_EXISTS' }
    New-Item -ItemType Directory -Path $Target | Out-Null
    foreach ($File in $Allowed) { Copy-Item -LiteralPath (Join-Path $Kit $File) -Destination (Join-Path $Target $File) }
    git -C $Repo add -- $Relative
    $Staged = @(git -C $Repo diff --cached --name-only)
    if ($Staged.Count -ne $Allowed.Count) { throw 'STOP_STAGED_COUNT' }
    foreach ($File in $Staged) {
        if ($File -cnotin $Paths) { throw 'STOP_UNEXPECTED_FILE' }
        if ((git -C $Repo hash-object --no-filters -- $File) -cne (git -C $Repo rev-parse ":$File")) { throw "STOP_STAGED_BYTES_CHANGED: $File" }
    }
    git -C $Repo commit -m 'Record V50.2 acquisition recovery and freeze V51 behavioral qualification'
    $Head = git -C $Repo rev-parse HEAD
    git -C $Repo push origin "HEAD:refs/heads/$Branch"
} else {
    if ((git -C $Repo rev-parse 'HEAD^') -cne $Base) { throw 'STOP_HEAD_CHANGED' }
    $Changed = @(git -C $Repo diff-tree --no-commit-id --name-only -r HEAD)
    if ($Changed.Count -ne $Paths.Count -or @($Changed | Where-Object { $_ -cnotin $Paths }).Count -ne 0) { throw 'STOP_RESUME_COMMIT_SCOPE' }
}
foreach ($File in $Allowed) {
    $LocalHash = (Get-FileHash -LiteralPath (Join-Path $Kit $File) -Algorithm SHA256).Hash
    if ((Get-FileHash -LiteralPath (Join-Path $Target $File) -Algorithm SHA256).Hash -cne $LocalHash) { throw 'STOP_PUBLICATION_FILE_DRIFT' }
    $Path = "$Relative/$File"
    if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse "HEAD:$Path")) { throw 'STOP_COMMITTED_BYTES' }
}
$Remote = @(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head) { throw 'STOP_REMOTE_VERIFICATION' }
Write-Host "PUBLICATION_REMOTE_COMMIT=$Head" -ForegroundColor Green
Write-Host 'V51: 20 fixed candidates; up to 20 missing public images; up to 40 offline behavioral controls.' -ForegroundColor Cyan
Write-Host 'No API key, no paid model requests, no task replacements.' -ForegroundColor Green
& $Python -B -S (Join-Path $Kit 'qualify51.py') --wp2 $WP2 --download (Join-Path $HOME 'Downloads') --source $Source
