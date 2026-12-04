param([string]$WP2='D:\WP2')
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference=$true
$Kit=$PSScriptRoot
$Python="$WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe"
$Overlay="$WP2\kits\T11_DJ13658_LAST_VECTOR_MEMORY_RECOVERY_V5_20261124\dependency_overlay"
$Download=Join-Path $HOME 'Downloads'
$Source=Join-Path $Download 'T11_V53_RQ3_OFFLINE_SELECTION_PREFLIGHT_SAFE_RESULT_da678f51ea07.zip'
$Repo="$WP2\research\track11-public-evidence-20261130"
$Branch='research/track-1-1-public-evidence-20261130'
$Base='61135893d4cd3909a87279545e118bfb16f9ea26'
$Url='https://github.com/AhmedEhabH/dependency-aware-selective-regeneration-benchmark.git'
$Auth='AUTHORIZE_V54_127_SEALED_EMBEDDINGS_USD_0_02_NO_SIP_OR_REPAIR'
if ($env:OPENROUTER_API_KEY) {throw 'STOP_EXISTING_API_KEY'}
if (-not (Test-Path -LiteralPath $Python -PathType Leaf) -or -not (Test-Path -LiteralPath $Overlay -PathType Container)) {throw 'STOP_DEPENDENCIES'}
if ((Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash.ToLowerInvariant() -cne 'ae44c573efce0b17a9e17f0f6511aab5b3e64da1fd1ef9895f3142d0f1783a4a') {throw 'STOP_SOURCE_HASH'}
$Mutex=[System.Threading.Mutex]::new($false,'Local\T11_DJANGO_V23_FIXED_COHORT_036c0b455326')
$Held=$false
$OldPath=$env:PYTHONPATH
$OldTest=$env:V54_TEST_SOURCE
try {
    $Held=$Mutex.WaitOne(0)
    if (-not $Held) {throw 'STOP_CONCURRENT_RUN'}
    $env:V54_TEST_SOURCE=$Source
    $env:PYTHONPATH=$Overlay
    & $Python -B -E -S "$Kit\test54.py"
    if ((git -C $Repo branch --show-current) -cne $Branch -or (git -C $Repo remote get-url origin) -cne $Url -or (git -C $Repo remote get-url --push origin) -cne $Url) {throw 'STOP_BRANCH_OR_REMOTE'}
    if (@(git -C $Repo status --porcelain).Count -ne 0) {throw 'STOP_DIRTY_ARCHIVE'}
    $Head=git -C $Repo rev-parse HEAD
    $Remote=@(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
    if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head) {throw 'STOP_REMOTE_HEAD'}
    $Prefix='track11-research-archive/continuations'
    $Files=[ordered]@{
        'V53/PROTOCOL.md'='V53_PROTOCOL.md'; 'V53/VALIDATION.txt'='V53_VALIDATION.txt'; 'V53/SHA256SUMS.txt'='V53_SHA256SUMS.txt';
        'V53/preflight53.py'='preflight53.py'; 'V53/test53.py'='test53.py'; 'V53/measure41.sh'='measure41.sh'; 'V53/telemetry36.py'='telemetry36.py'; 'V53/V53_SUMMARY.json'='V53_SUMMARY.json';
        'V54/PROTOCOL.md'='PROTOCOL.md'; 'V54/VALIDATION.txt'='VALIDATION.txt'; 'V54/acquire54.py'='acquire54.py'; 'V54/test54.py'='test54.py'; 'V54/RUN_V54.ps1'='RUN_V54.ps1'; 'V54/SHA256SUMS.txt'='SHA256SUMS.txt'; 'V54/preflight53.py'='preflight53.py'; 'V54/telemetry36.py'='telemetry36.py'; 'V54/V53_PROTOCOL.md'='V53_PROTOCOL.md'; 'V54/V53_VALIDATION.txt'='V53_VALIDATION.txt'; 'V54/V53_SHA256SUMS.txt'='V53_SHA256SUMS.txt'; 'V54/test53.py'='test53.py'; 'V54/measure41.sh'='measure41.sh'; 'V54/V53_SUMMARY.json'='V53_SUMMARY.json'
    }
    $Allowed=@($Files.Keys | ForEach-Object {"$Prefix/$_"})
    if ($Head -ceq $Base) {
        foreach ($D in @('V53','V54')) {if (Test-Path -LiteralPath (Join-Path $Repo "$Prefix/$D")) {throw 'STOP_PUBLICATION_TARGET_EXISTS'}}
        foreach ($D in @('V53','V54')) {New-Item -ItemType Directory -Path (Join-Path $Repo "$Prefix/$D") | Out-Null}
        foreach ($Rel in $Files.Keys) {Copy-Item -LiteralPath (Join-Path $Kit $Files[$Rel]) -Destination (Join-Path $Repo "$Prefix/$Rel")}
        git -C $Repo add -- "$Prefix/V53" "$Prefix/V54"
        $Staged=@(git -C $Repo diff --cached --name-only)
        if ($Staged.Count -ne $Allowed.Count -or @($Staged | Where-Object {$_ -cnotin $Allowed}).Count -ne 0) {throw 'STOP_STAGED_SET'}
        foreach ($Path in $Staged) {if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse ":$Path")) {throw "STOP_STAGED_BYTES: $Path"}}
        git -C $Repo commit -m 'Record V53 offline selection and freeze V54 exact embedding acquisition'
        $Head=git -C $Repo rev-parse HEAD
        foreach ($Path in $Allowed) {if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse "${Head}:$Path")) {throw 'STOP_COMMITTED_BYTES'}}
        git -C $Repo push origin "HEAD:refs/heads/$Branch"
    } else {
        # Permit a later keyless retry only after the exact same publication, never a different history.
        if ((git -C $Repo rev-parse 'HEAD^') -cne $Base) {throw 'STOP_ARCHIVE_HEAD_CHANGED'}
        $Changed=@(git -C $Repo diff-tree --no-commit-id --name-only -r HEAD)
        if ($Changed.Count -ne $Allowed.Count -or @($Changed | Where-Object {$_ -cnotin $Allowed}).Count -ne 0) {throw 'STOP_PUBLICATION_SET'}
        foreach ($Rel in $Files.Keys) {
            $Path="$Prefix/$Rel"
            if ((Get-FileHash -LiteralPath (Join-Path $Repo $Path)).Hash -cne (Get-FileHash -LiteralPath (Join-Path $Kit $Files[$Rel])).Hash -or (git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse "${Head}:$Path")) {throw 'STOP_PUBLICATION_DRIFT'}
        }
    }
    $Remote=@(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
    if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head) {throw 'STOP_REMOTE_VERIFICATION'}
    Write-Host "PUBLICATION_REMOTE_COMMIT=$Head" -ForegroundColor Green
    Write-Host '=== V54 KEYLESS LIVE ENDPOINT PREFLIGHT ===' -ForegroundColor Cyan
    & $Python -B "$Kit\acquire54.py" --wp2 $WP2 --source $Source --download $Download --mode preflight
    Write-Host 'WARNING: NEXT STAGE IS PAID. 127 EMBEDDING POSTs ONLY; NEW PLANNING CAP USD 0.02. SIP AND REPAIR FORBIDDEN.' -ForegroundColor Yellow
    Write-Host 'Historical guard is not a guaranteed invoice cap; the V44 Qwen budget remains separate. No automatic retries.' -ForegroundColor Yellow
    $Choice=Read-Host "Type $Auth or ENTER to stop"
    if ($Choice -cne $Auth) {Write-Host 'STOP_NO_PAID_AUTHORIZATION';return}
    $Secure=Read-Host 'OpenRouter API key (hidden; not saved)' -AsSecureString
    $Ptr=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secure)
    try {
        $env:OPENROUTER_API_KEY=[Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr)
        if (-not $env:OPENROUTER_API_KEY) {throw 'STOP_EMPTY_KEY'}
        & $Python -B "$Kit\acquire54.py" --wp2 $WP2 --source $Source --download $Download --mode paid --authorization $Auth
    } finally {
        Remove-Item Env:OPENROUTER_API_KEY -ErrorAction SilentlyContinue
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr)
        $Secure.Dispose()
    }
} finally {
    $env:PYTHONPATH=$OldPath
    $env:V54_TEST_SOURCE=$OldTest
    if ($Held) {$Mutex.ReleaseMutex()}
    $Mutex.Dispose()
}
