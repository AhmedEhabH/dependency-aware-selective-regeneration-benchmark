param([string]$WP2='D:\WP2')
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference=$true
$Kit=$PSScriptRoot
$Python="$WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe"
$Download=Join-Path $HOME 'Downloads'
$Repo="$WP2\research\track11-public-evidence-20261130"
$Branch='research/track-1-1-public-evidence-20261130'
$Base='537d2e77f3447f6317830180d4cbdd99537c59a2'
$Url='https://github.com/AhmedEhabH/dependency-aware-selective-regeneration-benchmark.git'
if ($env:OPENROUTER_API_KEY) {throw 'STOP_EXISTING_API_KEY'}
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {throw 'STOP_PYTHON'}
$Mutex=[System.Threading.Mutex]::new($false,'Local\T11_DJANGO_V23_FIXED_COHORT_036c0b455326')
$Held=$false
try {
    $Held=$Mutex.WaitOne(0)
    if (-not $Held) {throw 'STOP_CONCURRENT_RUN'}
    & $Python -B -E -S "$Kit\test62.py"
    & $Python -B -E -S "$Kit\test63.py"
    $Auth = 'AUTHORIZE_V63_401_RESUBMIT_AND_95_VENICE_USD_10'
    Write-Host 'One historical HTTP 401 is retained; no automatic retries. Guard including reserve: USD 9.81034240.' -ForegroundColor Yellow
    $Choice = Read-Host "Type $Auth or ENTER to stop"
    if ($Choice -cne $Auth) {Write-Host 'NOT_AUTHORIZED; NEW_MODEL_POSTS=0'; return}
    $Key = Read-Host 'Paste OpenRouter API key ONCE (masked)' -AsSecureString
    $Ptr = [IntPtr]::Zero
    $Plain = $null
    $Proc = $null
    try {
        $Ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Key)
        $Plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr)
        if ($Plain -cnotmatch '^sk-or-[A-Za-z0-9_-]{10,240}$' -or [regex]::Matches($Plain,'sk-or-').Count -ne 1) {throw 'STOP_KEY_FORMAT_OR_MULTIPLE_PASTE; NO POST'}
        $Psi = [Diagnostics.ProcessStartInfo]::new()
        $Psi.FileName = $Python
        $Psi.UseShellExecute = $false
        $Psi.RedirectStandardInput = $true
        $Psi.StandardInputEncoding = [Text.UTF8Encoding]::new($false)
        foreach ($Arg in @('-B','-E','-S',"$Kit\dispatch63.py",'--wp2',$WP2,'--download',$Download)) { $Psi.ArgumentList.Add($Arg) }
        $Proc = [Diagnostics.Process]::Start($Psi)
        $Proc.StandardInput.WriteLine($Auth)
        $Proc.StandardInput.WriteLine($Plain)
        $Proc.StandardInput.Close()
        $Plain = $null
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr)
        $Ptr = [IntPtr]::Zero
        $Key.Dispose()
        $Key = $null
        $Proc.WaitForExit()
        if ($Proc.ExitCode -ne 0) {throw "STOP_V63_DISPATCH_EXIT_$($Proc.ExitCode); KEEP_ALL_RECEIPTS"}
    } finally {
        $Plain = $null
        if ($Ptr -ne [IntPtr]::Zero) {[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr)}
        if ($null -ne $Key) {$Key.Dispose()}
        if ($null -ne $Proc) {$Proc.Dispose()}
    }
    Write-Host '=== V63 ACQUISITION COMPLETE; STATIC PUBLICATION PREFLIGHT ===' -ForegroundColor Cyan
    if ((git -C $Repo branch --show-current) -cne $Branch -or (git -C $Repo remote get-url origin) -cne $Url -or (git -C $Repo remote get-url --push origin) -cne $Url) {throw 'STOP_BRANCH_OR_REMOTE'}
    if (@(git -C $Repo status --porcelain).Count -ne 0) {throw 'STOP_DIRTY_ARCHIVE'}
    $Head=git -C $Repo rev-parse HEAD
    $Remote=@(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
    if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head -or $Head -cne $Base) {throw 'STOP_PUBLICATION_HEAD_CHANGED; DO NOT FORCE PUSH OR REPLAY'}
    $Relative='track11-research-archive/continuations/V63'
    $Target=Join-Path $Repo $Relative
    $Files=@('PROTOCOL.md','V61_BLOCKER_AND_V62_AMENDMENT.md','dispatch61_frozen.py','VALIDATION.txt','dispatch62.py','test62.py','dispatch63.py','test63.py','RUN_V63.ps1','PUBLIC_SHA256SUMS.txt')
    $Allowed=@($Files | ForEach-Object {"$Relative/$_"})
    if (Test-Path -LiteralPath $Target) {throw 'STOP_TARGET_EXISTS'}
    New-Item -ItemType Directory -Path $Target | Out-Null
    foreach ($File in $Files) {Copy-Item -LiteralPath (Join-Path $Kit $File) -Destination (Join-Path $Target $File)}
    git -C $Repo add -- $Relative
    $Staged=@(git -C $Repo diff --cached --name-only)
    if ($Staged.Count -ne $Allowed.Count -or @($Staged | Where-Object {$_ -cnotin $Allowed}).Count -ne 0) {throw 'STOP_STAGED_SET'}
    foreach ($Path in $Staged) {if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse ":$Path")) {throw 'STOP_STAGED_BYTES'}}
    git -C $Repo commit -m 'Record V62 HTTP 401 and V63 authenticated Venice continuation harness'
    $Head=git -C $Repo rev-parse HEAD
    foreach ($Path in $Allowed) {if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse "${Head}:$Path")) {throw 'STOP_COMMITTED_BYTES'}}
    git -C $Repo push origin "HEAD:refs/heads/$Branch"
    $Remote=@(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
    if ($Remote.Count -ne 1 -or ($Remote[0] -split '\s+')[0] -cne $Head) {throw 'STOP_REMOTE_VERIFICATION'}
    Write-Host "PUBLICATION_REMOTE_COMMIT=$Head" -ForegroundColor Green
} finally {
    if ($Held) {$Mutex.ReleaseMutex()}
    $Mutex.Dispose()
}
