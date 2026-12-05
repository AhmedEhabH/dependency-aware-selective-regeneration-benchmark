param([string]$WP2='D:\WP2')
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference=$true
$Kit=$PSScriptRoot
$Python="$WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe"
$Overlay="$WP2\kits\T11_DJ13658_LAST_VECTOR_MEMORY_RECOVERY_V5_20261124\dependency_overlay"
$Download=Join-Path $HOME 'Downloads'
$V56=Join-Path $Download 'T11_V56_RQ3_SIP_ACQUISITION_SAFE_RESULT_949cf98eda63.zip'
$V55=Join-Path $Download 'T11_V55_RQ3_DENSE_HISTORY_PREFLIGHT_SAFE_RESULT_b4a1c2a6c216.zip'
$V57=Join-Path $Download 'T11_V57_RQ3_SIP_RECEIPT_AUDIT_SAFE_RESULT_a56faf503232.zip'
$Selector=Join-Path $Download 'T11_V58_PINNED_SELECTOR_SOURCE.zip'
$Repo="$WP2\research\track11-public-evidence-20261130"
$Branch='research/track-1-1-public-evidence-20261130'
$Base='f826480256f2d4db074c596fe832858585c1616f'
$Url='https://github.com/AhmedEhabH/dependency-aware-selective-regeneration-benchmark.git'
if ($env:OPENROUTER_API_KEY) {throw 'STOP_EXISTING_API_KEY'}
if (-not (Test-Path -LiteralPath $Python -PathType Leaf) -or -not (Test-Path -LiteralPath $Overlay -PathType Container)) {throw 'STOP_DEPENDENCIES'}
foreach ($Pair in @(@($V56,'0c2a78a992682758ba0df4aaf3f57bfe0a4a56f2d3b3906ba665bed001e81418'),@($V55,'4c5e743fa748fdc3e896995d028faa8f479486c7a5161226591039373d81d9ff'))) {
    if ((Get-FileHash -LiteralPath $Pair[0] -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Pair[1]) {throw 'STOP_SOURCE_HASH'}
}
$Mutex=[System.Threading.Mutex]::new($false,'Local\T11_DJANGO_V23_FIXED_COHORT_036c0b455326')
$Held=$false
$OldPath=$env:PYTHONPATH
$OldTest=$env:V58_TEST_REPORT
$OldSelector=$env:V58_TEST_SOURCE
try {
    $Held=$Mutex.WaitOne(0)
    if (-not $Held) {throw 'STOP_CONCURRENT_RUN'}
    $env:V58_TEST_REPORT=$V57
    $env:V58_TEST_SOURCE=$Selector
    if ((Get-FileHash -LiteralPath $V57 -Algorithm SHA256).Hash.ToLowerInvariant() -cne 'a472d310e1b994abc2074c879d3f5bcb68fbe8fe1dd6ededdf5681b9ef9737c9') {throw 'STOP_V57_HASH'}
    if ((Get-FileHash -LiteralPath $Selector -Algorithm SHA256).Hash.ToLowerInvariant() -cne '8b019fa8e90a2e281678f60b37597726209f4da87fb2ff46dbec77256aafea6a') {throw 'STOP_SELECTOR_EXPORT_HASH'}
    $env:PYTHONPATH=$Overlay
    & $Python -B -E -S "$Kit\test58.py"
    & $Python -B "$Kit\score58.py" --wp2 $WP2 --v57 $V57 --v56 $V56 --v55 $V55 --download $Download
    Write-Host '=== V58 OFFLINE SCORING PASSED; PUBLICATION PREFLIGHT ===' -ForegroundColor Green
    if ((git -C $Repo branch --show-current) -cne $Branch -or (git -C $Repo remote get-url origin) -cne $Url -or (git -C $Repo remote get-url --push origin) -cne $Url) {throw 'STOP_BRANCH_OR_REMOTE'}
    if (@(git -C $Repo status --porcelain).Count -ne 0) {throw 'STOP_DIRTY_ARCHIVE'}
    $Head=git -C $Repo rev-parse HEAD
    $Remote=@(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
    if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head -or $Head -cne $Base) {throw 'STOP_PUBLICATION_HEAD_CHANGED; DO NOT FORCE PUSH'}
    $Relative='track11-research-archive/continuations/V58'
    $Target=Join-Path $Repo $Relative
    $Files=@('PROTOCOL.md','T11_V57_CLOSEOUT_LATENCY_NOTE_20261205.md','VALIDATION.txt','score58.py','test58.py','RUN_V58.ps1','SHA256SUMS.txt')
    $Allowed=@($Files | ForEach-Object {"$Relative/$_"})
    if (Test-Path -LiteralPath $Target) {throw 'STOP_TARGET_EXISTS'}
    New-Item -ItemType Directory -Path $Target | Out-Null
    foreach ($File in $Files) {Copy-Item -LiteralPath (Join-Path $Kit $File) -Destination (Join-Path $Target $File)}
    git -C $Repo add -- $Relative
    $Staged=@(git -C $Repo diff --cached --name-only)
    if ($Staged.Count -ne $Allowed.Count -or @($Staged | Where-Object {$_ -cnotin $Allowed}).Count -ne 0) {throw 'STOP_STAGED_SET'}
    foreach ($Path in $Staged) {if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse ":$Path")) {throw 'STOP_STAGED_BYTES'}}
    git -C $Repo commit -m 'Record V57 closeout and add V58 frozen offline scoring'
    $Head=git -C $Repo rev-parse HEAD
    foreach ($Path in $Allowed) {if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse "${Head}:$Path")) {throw 'STOP_COMMITTED_BYTES'}}
    git -C $Repo push origin "HEAD:refs/heads/$Branch"
    $Remote=@(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
    if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head) {throw 'STOP_REMOTE_VERIFICATION'}
    Write-Host "PUBLICATION_REMOTE_COMMIT=$Head" -ForegroundColor Green
} finally {
    $env:PYTHONPATH=$OldPath
    $env:V58_TEST_REPORT=$OldTest
    $env:V58_TEST_SOURCE=$OldSelector
    if ($Held) {$Mutex.ReleaseMutex()}
    $Mutex.Dispose()
}
