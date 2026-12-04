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
$Repo="$WP2\research\track11-public-evidence-20261130"
$Branch='research/track-1-1-public-evidence-20261130'
$Base='6907572b8477e8ffcd01f530804d27be3b9553a2'
$Url='https://github.com/AhmedEhabH/dependency-aware-selective-regeneration-benchmark.git'
if ($env:OPENROUTER_API_KEY) {throw 'STOP_EXISTING_API_KEY'}
if (-not (Test-Path -LiteralPath $Python -PathType Leaf) -or -not (Test-Path -LiteralPath $Overlay -PathType Container)) {throw 'STOP_DEPENDENCIES'}
foreach ($Pair in @(@($V56,'0c2a78a992682758ba0df4aaf3f57bfe0a4a56f2d3b3906ba665bed001e81418'),@($V55,'4c5e743fa748fdc3e896995d028faa8f479486c7a5161226591039373d81d9ff'))) {
    if ((Get-FileHash -LiteralPath $Pair[0] -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Pair[1]) {throw 'STOP_SOURCE_HASH'}
}
$Mutex=[System.Threading.Mutex]::new($false,'Local\T11_DJANGO_V23_FIXED_COHORT_036c0b455326')
$Held=$false
$OldPath=$env:PYTHONPATH
$OldTest=$env:V57_TEST_SOURCE
try {
    $Held=$Mutex.WaitOne(0)
    if (-not $Held) {throw 'STOP_CONCURRENT_RUN'}
    $env:V57_TEST_SOURCE=$V56
    $env:PYTHONPATH=$Overlay
    & $Python -B -E -S "$Kit\test57.py"
    & $Python -B "$Kit\audit57.py" --wp2 $WP2 --v56 $V56 --v55 $V55 --download $Download
    Write-Host '=== V57 OFFLINE AUDIT PASSED; PUBLICATION PREFLIGHT ===' -ForegroundColor Green
    if ((git -C $Repo branch --show-current) -cne $Branch -or (git -C $Repo remote get-url origin) -cne $Url -or (git -C $Repo remote get-url --push origin) -cne $Url) {throw 'STOP_BRANCH_OR_REMOTE'}
    if (@(git -C $Repo status --porcelain).Count -ne 0) {throw 'STOP_DIRTY_ARCHIVE'}
    $Head=git -C $Repo rev-parse HEAD
    $Remote=@(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
    if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head -or $Head -cne $Base) {throw 'STOP_PUBLICATION_HEAD_CHANGED; DO NOT FORCE PUSH'}
    $Relative='track11-research-archive/continuations/V57'
    $Target=Join-Path $Repo $Relative
    $Files=@('PROTOCOL.md','RESULT_AUDIT_20261205.md','VALIDATION.txt','audit57.py','test57.py','RUN_V57.ps1','SHA256SUMS.txt')
    $Allowed=@($Files | ForEach-Object {"$Relative/$_"})
    if (Test-Path -LiteralPath $Target) {throw 'STOP_TARGET_EXISTS'}
    New-Item -ItemType Directory -Path $Target | Out-Null
    foreach ($File in $Files) {Copy-Item -LiteralPath (Join-Path $Kit $File) -Destination (Join-Path $Target $File)}
    git -C $Repo add -- $Relative
    $Staged=@(git -C $Repo diff --cached --name-only)
    if ($Staged.Count -ne $Allowed.Count -or @($Staged | Where-Object {$_ -cnotin $Allowed}).Count -ne 0) {throw 'STOP_STAGED_SET'}
    foreach ($Path in $Staged) {if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse ":$Path")) {throw 'STOP_STAGED_BYTES'}}
    git -C $Repo commit -m 'Record V56 actual SIP evidence and add V57 offline receipt audit gate'
    $Head=git -C $Repo rev-parse HEAD
    foreach ($Path in $Allowed) {if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse "${Head}:$Path")) {throw 'STOP_COMMITTED_BYTES'}}
    git -C $Repo push origin "HEAD:refs/heads/$Branch"
    $Remote=@(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
    if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head) {throw 'STOP_REMOTE_VERIFICATION'}
    Write-Host "PUBLICATION_REMOTE_COMMIT=$Head" -ForegroundColor Green
} finally {
    $env:PYTHONPATH=$OldPath
    $env:V57_TEST_SOURCE=$OldTest
    if ($Held) {$Mutex.ReleaseMutex()}
    $Mutex.Dispose()
}
