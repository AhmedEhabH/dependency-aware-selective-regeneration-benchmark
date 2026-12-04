param([string]$WP2='D:\WP2')
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference=$true
$Kit=$PSScriptRoot
$Python="$WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe"
$Overlay="$WP2\kits\T11_DJ13658_LAST_VECTOR_MEMORY_RECOVERY_V5_20261124\dependency_overlay"
$Download=Join-Path $HOME 'Downloads'
$V53=Join-Path $Download 'T11_V53_RQ3_OFFLINE_SELECTION_PREFLIGHT_SAFE_RESULT_da678f51ea07.zip'
$V54=Join-Path $Download 'T11_V54_RQ3_EMBEDDING_ACQUISITION_SAFE_RESULT_9dfafff36a36.zip'
$Repo="$WP2\research\track11-public-evidence-20261130"
$Branch='research/track-1-1-public-evidence-20261130'
$Base='08ea2c30dca02b36f20bf896ac921bb41621414a'
$Url='https://github.com/AhmedEhabH/dependency-aware-selective-regeneration-benchmark.git'
if ($env:OPENROUTER_API_KEY) {throw 'STOP_EXISTING_API_KEY'}
if (-not (Test-Path -LiteralPath $Python -PathType Leaf) -or -not (Test-Path -LiteralPath $Overlay -PathType Container)) {throw 'STOP_DEPENDENCIES'}
if ((Get-FileHash -LiteralPath $V53 -Algorithm SHA256).Hash.ToLowerInvariant() -cne 'ae44c573efce0b17a9e17f0f6511aab5b3e64da1fd1ef9895f3142d0f1783a4a' -or (Get-FileHash -LiteralPath $V54 -Algorithm SHA256).Hash.ToLowerInvariant() -cne 'aba482efb75d9c361c6e669ff26ef0cdb75784a33294669f4e2bd963ce530e05') {throw 'STOP_SOURCE_HASH'}
$Mutex=[System.Threading.Mutex]::new($false,'Local\T11_DJANGO_V23_FIXED_COHORT_036c0b455326')
$Held=$false
$OldPath=$env:PYTHONPATH
$OldTest=$env:V55_TEST_SOURCE
try {
    $Held=$Mutex.WaitOne(0)
    if (-not $Held) {throw 'STOP_CONCURRENT_RUN'}
    $env:V55_TEST_SOURCE=$V54
    $env:PYTHONPATH=$Overlay
    & $Python -B -E -S "$Kit\test55.py"
    if ((git -C $Repo branch --show-current) -cne $Branch -or (git -C $Repo remote get-url origin) -cne $Url -or (git -C $Repo remote get-url --push origin) -cne $Url) {throw 'STOP_BRANCH_OR_REMOTE'}
    if (@(git -C $Repo status --porcelain).Count -ne 0) {throw 'STOP_DIRTY_ARCHIVE'}
    $Head=git -C $Repo rev-parse HEAD
    $Remote=@(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
    if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head) {throw 'STOP_REMOTE_HEAD'}
    $Relative='track11-research-archive/continuations/V55'
    $Target=Join-Path $Repo $Relative
    $Files=@('PROTOCOL.md','VALIDATION.txt','V54_SUMMARY.json','prepare55.py','test55.py','RUN_V55.ps1','SHA256SUMS.txt')
    $Allowed=@($Files | ForEach-Object {"$Relative/$_"})
    if ($Head -ceq $Base) {
        if (Test-Path -LiteralPath $Target) {throw 'STOP_TARGET_EXISTS'}
        New-Item -ItemType Directory -Path $Target | Out-Null
        foreach ($File in $Files) {Copy-Item -LiteralPath (Join-Path $Kit $File) -Destination (Join-Path $Target $File)}
        git -C $Repo add -- $Relative
        $Staged=@(git -C $Repo diff --cached --name-only)
        if ($Staged.Count -ne $Allowed.Count -or @($Staged | Where-Object {$_ -cnotin $Allowed}).Count -ne 0) {throw 'STOP_STAGED_SET'}
        foreach ($Path in $Staged) {if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse ":$Path")) {throw 'STOP_STAGED_BYTES'}}
        git -C $Repo commit -m 'Record V54 embedding acquisition and freeze V55 dense history preflight'
        $Head=git -C $Repo rev-parse HEAD
        foreach ($Path in $Allowed) {if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse "${Head}:$Path")) {throw 'STOP_COMMITTED_BYTES'}}
        git -C $Repo push origin "HEAD:refs/heads/$Branch"
    } else {
        if ((git -C $Repo rev-parse 'HEAD^') -cne $Base) {throw 'STOP_ARCHIVE_HEAD_CHANGED'}
        $Changed=@(git -C $Repo diff-tree --no-commit-id --name-only -r HEAD)
        if ($Changed.Count -ne $Allowed.Count -or @($Changed | Where-Object {$_ -cnotin $Allowed}).Count -ne 0) {throw 'STOP_PUBLICATION_SET'}
        foreach ($File in $Files) {if ((Get-FileHash -LiteralPath (Join-Path $Target $File)).Hash -cne (Get-FileHash -LiteralPath (Join-Path $Kit $File)).Hash) {throw 'STOP_PUBLICATION_DRIFT'}}
        foreach ($Path in $Allowed) {if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse "${Head}:$Path")) {throw 'STOP_COMMITTED_BYTES'}}
    }
    $Remote=@(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
    if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head) {throw 'STOP_REMOTE_VERIFICATION'}
    Write-Host "PUBLICATION_REMOTE_COMMIT=$Head" -ForegroundColor Green
    Write-Host 'No API key, no POST, no Docker or behavioral reruns.' -ForegroundColor Green
    Write-Host 'Local dense/history work followed by keyless SIP endpoint metadata GET only.' -ForegroundColor Cyan
    & $Python -B "$Kit\prepare55.py" --wp2 $WP2 --v53 $V53 --v54 $V54 --download $Download
} finally {
    $env:PYTHONPATH=$OldPath
    $env:V55_TEST_SOURCE=$OldTest
    if ($Held) {$Mutex.ReleaseMutex()}
    $Mutex.Dispose()
}
