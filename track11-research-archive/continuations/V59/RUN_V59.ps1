param([string]$WP2='D:\WP2')
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference=$true
$Kit=$PSScriptRoot
$Python="$WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe"
$Overlay="$WP2\kits\T11_DJ13658_LAST_VECTOR_MEMORY_RECOVERY_V5_20261124\dependency_overlay"
$Download=Join-Path $HOME 'Downloads'
$V58=Join-Path $Download 'T11_V58_RQ3_FROZEN_SCORING_SAFE_RESULT_12b80a22d5ed.zip'
$Repo="$WP2\research\track11-public-evidence-20261130"
$Branch='research/track-1-1-public-evidence-20261130'
$Base='26403c437aa04a1d026917749ead23b9cb3f070a'
$Url='https://github.com/AhmedEhabH/dependency-aware-selective-regeneration-benchmark.git'
if ($env:OPENROUTER_API_KEY) {throw 'STOP_EXISTING_API_KEY'}
if (-not (Test-Path -LiteralPath $Python -PathType Leaf) -or -not (Test-Path -LiteralPath $Overlay -PathType Container)) {throw 'STOP_DEPENDENCIES'}
if ((Get-FileHash -LiteralPath $V58 -Algorithm SHA256).Hash.ToLowerInvariant() -cne '969a9a7412eaf810da7c1fa6f00301c19bfd28833a395e35d968c954cf14ee76') {throw 'STOP_SOURCE_HASH'}
$Mutex=[System.Threading.Mutex]::new($false,'Local\T11_DJANGO_V23_FIXED_COHORT_036c0b455326')
$Held=$false
$OldPath=$env:PYTHONPATH
$OldTest=$env:V59_TEST_REPORT
try {
    $Held=$Mutex.WaitOne(0)
    if (-not $Held) {throw 'STOP_CONCURRENT_RUN'}
    $env:V59_TEST_REPORT=$V58
    $env:PYTHONPATH=$Overlay
    & $Python -B -E -S "$Kit\test59.py"
    if ($LASTEXITCODE -ne 0) {throw 'STOP_TESTS'}
    & $Python -B "$Kit\preflight59.py" --wp2 $WP2 --source $V58 --download $Download
    if ($LASTEXITCODE -ne 0) {throw 'STOP_PREFLIGHT'}
    Write-Host '=== V59 CANDIDATE PREFLIGHT FINISHED; PUBLICATION PREFLIGHT ===' -ForegroundColor Cyan
    if ((git -C $Repo branch --show-current) -cne $Branch -or (git -C $Repo remote get-url origin) -cne $Url -or (git -C $Repo remote get-url --push origin) -cne $Url) {throw 'STOP_BRANCH_OR_REMOTE'}
    if (@(git -C $Repo status --porcelain).Count -ne 0) {throw 'STOP_DIRTY_ARCHIVE'}
    $Head=git -C $Repo rev-parse HEAD
    $Remote=@(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
    if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head -or $Head -cne $Base) {throw 'STOP_PUBLICATION_HEAD_CHANGED; DO NOT FORCE PUSH'}
    $Relative='track11-research-archive/continuations/V59'
    $Target=Join-Path $Repo $Relative
    $Files=@('PROTOCOL.md','V58_RESULT_AUDIT_20261205.md','VALIDATION.txt','preflight59.py','test59.py','RUN_V59.ps1','SHA256SUMS.txt')
    $Allowed=@($Files | ForEach-Object {"$Relative/$_"})
    if (Test-Path -LiteralPath $Target) {throw 'STOP_TARGET_EXISTS'}
    New-Item -ItemType Directory -Path $Target | Out-Null
    foreach ($File in $Files) {Copy-Item -LiteralPath (Join-Path $Kit $File) -Destination (Join-Path $Target $File)}
    git -C $Repo add -- $Relative
    $Staged=@(git -C $Repo diff --cached --name-only)
    if ($Staged.Count -ne $Allowed.Count -or @($Staged | Where-Object {$_ -cnotin $Allowed}).Count -ne 0) {throw 'STOP_STAGED_SET'}
    foreach ($Path in $Staged) {if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse ":$Path")) {throw 'STOP_STAGED_BYTES'}}
    git -C $Repo commit -m 'Record V58 closeout and prepare V59 offline repair candidates'
    $Head=git -C $Repo rev-parse HEAD
    foreach ($Path in $Allowed) {if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse "${Head}:$Path")) {throw 'STOP_COMMITTED_BYTES'}}
    git -C $Repo push origin "HEAD:refs/heads/$Branch"
    $Remote=@(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
    if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head) {throw 'STOP_REMOTE_VERIFICATION'}
    Write-Host "PUBLICATION_REMOTE_COMMIT=$Head" -ForegroundColor Green
} finally {
    $env:PYTHONPATH=$OldPath
    $env:V59_TEST_REPORT=$OldTest
    if ($Held) {$Mutex.ReleaseMutex()}
    $Mutex.Dispose()
}
