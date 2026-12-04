param([string]$WP2='D:\WP2')
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference=$true
$Kit=$PSScriptRoot
$Python="$WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe"
$Overlay="$WP2\kits\T11_DJ13658_LAST_VECTOR_MEMORY_RECOVERY_V5_20261124\dependency_overlay"
$Download=Join-Path $HOME 'Downloads'
$Source=Join-Path $Download 'T11_V55_RQ3_DENSE_HISTORY_PREFLIGHT_SAFE_RESULT_b4a1c2a6c216.zip'
$Auth='AUTHORIZE_V56_19_SEALED_SIP_USD_0_60_NO_REPAIR'
$Repo="$WP2\research\track11-public-evidence-20261130"
$Branch='research/track-1-1-public-evidence-20261130'
$Base='5c087e3c347c41d8735158491c121388ed2114f5'
$Url='https://github.com/AhmedEhabH/dependency-aware-selective-regeneration-benchmark.git'
if ($env:OPENROUTER_API_KEY) {throw 'STOP_EXISTING_API_KEY'}
if (-not (Test-Path -LiteralPath $Python -PathType Leaf) -or -not (Test-Path -LiteralPath $Overlay -PathType Container)) {throw 'STOP_DEPENDENCIES'}
if ((Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash.ToLowerInvariant() -cne '4c5e743fa748fdc3e896995d028faa8f479486c7a5161226591039373d81d9ff') {throw 'STOP_SOURCE_HASH'}
$Mutex=[System.Threading.Mutex]::new($false,'Local\T11_DJANGO_V23_FIXED_COHORT_036c0b455326')
$Held=$false
$OldPath=$env:PYTHONPATH
$OldTest=$env:V56_TEST_SOURCE
try {
    $Held=$Mutex.WaitOne(0)
    if (-not $Held) {throw 'STOP_CONCURRENT_RUN'}
    $env:V56_TEST_SOURCE=$Source
    $env:PYTHONPATH=$Overlay
    & $Python -B -E -S "$Kit\test56.py"
    if ((git -C $Repo branch --show-current) -cne $Branch -or (git -C $Repo remote get-url origin) -cne $Url -or (git -C $Repo remote get-url --push origin) -cne $Url) {throw 'STOP_BRANCH_OR_REMOTE'}
    if (@(git -C $Repo status --porcelain).Count -ne 0) {throw 'STOP_DIRTY_ARCHIVE'}
    $Head=git -C $Repo rev-parse HEAD
    $Remote=@(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
    if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head) {throw 'STOP_REMOTE_HEAD'}
    $Relative='track11-research-archive/continuations/V56'
    $Target=Join-Path $Repo $Relative
    $Files=@('PROTOCOL.md','VALIDATION.txt','V55_SUMMARY.json','acquire56.py','test56.py','RUN_V56.ps1','SHA256SUMS.txt')
    $Allowed=@($Files | ForEach-Object {"$Relative/$_"})
    if ($Head -ceq $Base) {
        if (Test-Path -LiteralPath $Target) {throw 'STOP_TARGET_EXISTS'}
        New-Item -ItemType Directory -Path $Target | Out-Null
        foreach ($File in $Files) {Copy-Item -LiteralPath (Join-Path $Kit $File) -Destination (Join-Path $Target $File)}
        git -C $Repo add -- $Relative
        $Staged=@(git -C $Repo diff --cached --name-only)
        if ($Staged.Count -ne $Allowed.Count -or @($Staged | Where-Object {$_ -cnotin $Allowed}).Count -ne 0) {throw 'STOP_STAGED_SET'}
        foreach ($Path in $Staged) {if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse ":$Path")) {throw 'STOP_STAGED_BYTES'}}
        git -C $Repo commit -m 'Record V55 dense history completion and freeze V56 sealed SIP acquisition'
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
    Write-Host '=== V56 KEYLESS ENDPOINT PREFLIGHT ===' -ForegroundColor Cyan
    & $Python -B "$Kit\acquire56.py" --wp2 $WP2 --source $Source --download $Download --mode preflight
    Write-Host 'WARNING: PAID STAGE. 19 SEALED SIP POSTs ONLY. NEW PLANNING CAP USD 0.60.' -ForegroundColor Yellow
    Write-Host 'Historical guard USD 0.5305978 is not a guaranteed invoice cap. No repair, no embedding, no automatic replay.' -ForegroundColor Yellow
    $Choice=Read-Host "Type $Auth or ENTER to stop"
    if ($Choice -cne $Auth) {Write-Host 'STOP_NO_PAID_AUTHORIZATION';return}
    $Secure=Read-Host 'OpenRouter API key (hidden; not saved)' -AsSecureString
    $Ptr=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secure)
    try {
        $env:OPENROUTER_API_KEY=[Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr)
        if (-not $env:OPENROUTER_API_KEY) {throw 'STOP_EMPTY_KEY'}
        & $Python -B "$Kit\acquire56.py" --wp2 $WP2 --source $Source --download $Download --mode paid --authorization $Auth
    } finally {
        Remove-Item Env:OPENROUTER_API_KEY -ErrorAction SilentlyContinue
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr)
        $Secure.Dispose()
    }
} finally {
    $env:PYTHONPATH=$OldPath
    $env:V56_TEST_SOURCE=$OldTest
    if ($Held) {$Mutex.ReleaseMutex()}
    $Mutex.Dispose()
}
