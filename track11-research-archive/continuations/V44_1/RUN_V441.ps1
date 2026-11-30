$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference=$true
$Kit=$PSScriptRoot
$WP2='D:\WP2'
$Original=Join-Path $WP2 'kits\T11_DJANGO_CONTROLLED_POLICY_DISPATCH_V44_20261130'
$Python=Join-Path $WP2 'kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
$Download=Join-Path $HOME 'Downloads'
$StopZip=Join-Path $Download 'T11_DJANGO_CONTROLLED_POLICY_DISPATCH_V44_20261130_SAFE_RESULT_d6eacd88627d.zip'
$Repo=Join-Path $WP2 'research\track11-public-evidence-20261130'
$Branch='research/track-1-1-public-evidence-20261130'
$Base='58be2e7fd2fb1becd646e88945fc76f74d5ca09a'
$Url='https://github.com/AhmedEhabH/dependency-aware-selective-regeneration-benchmark.git'
$Auth='AUTHORIZE_V44_1_CLAUDE_FIRST_54_OF_108_USD_10_CUMULATIVE'
$Rel='track11-research-archive/continuations/V44_1'
$Target=Join-Path $Repo $Rel
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY_ENVIRONMENT' }
foreach ($Line in Get-Content -LiteralPath (Join-Path $Kit 'SHA256SUMS.txt')) {
    if ($Line -notmatch '^([a-f0-9]{64})  ([a-zA-Z0-9_.-]+)$') { throw 'STOP_MANIFEST_FORMAT' }
    $Expected=$Matches[1]; $File=Join-Path $Kit $Matches[2]
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) { throw "STOP_KIT_DRIFT: $File" }
}
function Get-RemoteHead {
    $Refs=@(git -C $Repo ls-remote --heads origin "refs/heads/$Branch")
    if ($Refs.Count -ne 1) { throw 'STOP_REMOTE_BRANCH_MISSING' }
    return ($Refs[0] -split '\s+')[0]
}
function Assert-Git {
    if ((git -C $Repo branch --show-current) -cne $Branch) { throw 'STOP_BRANCH' }
    if ((git -C $Repo remote get-url origin) -cne $Url -or (git -C $Repo remote get-url --push origin) -cne $Url) { throw 'STOP_REMOTE_URL' }
    git -C $Repo merge-base --is-ancestor $Base HEAD
    if ((git -C $Repo rev-parse HEAD) -cne (Get-RemoteHead)) { throw 'STOP_LOCAL_REMOTE_DIVERGENCE' }
    if (@(git -C $Repo status --porcelain --untracked-files=all).Count -ne 0) { throw 'STOP_DIRTY_PUBLICATION_REPO' }
}
function Publish([string]$Message, [hashtable]$Files) {
    Assert-Git
    if (-not (Test-Path -LiteralPath $Target)) { New-Item -ItemType Directory -Path $Target | Out-Null }
    foreach ($Name in $Files.Keys) {
        if ($Name -notmatch '^[A-Za-z0-9_.-]+$') { throw 'STOP_PUBLICATION_FILENAME' }
        $Src=$Files[$Name];$Dst=Join-Path $Target $Name
        if (Test-Path -LiteralPath $Dst) {
            if ((Get-FileHash -LiteralPath $Src).Hash -cne (Get-FileHash -LiteralPath $Dst).Hash) { throw 'STOP_PUBLICATION_EXISTING_DRIFT' }
        } else { Copy-Item -LiteralPath $Src -Destination $Dst }
        git -C $Repo add -- "$Rel/$Name"
    }
    $Staged=@(git -C $Repo diff --cached --name-only)
    foreach ($Path in $Staged) {
        if (-not $Path.StartsWith("$Rel/")) { throw 'STOP_UNRELATED_STAGED_FILE' }
        $Name=$Path.Substring($Rel.Length+1)
        if (-not $Files.ContainsKey($Name)) { throw 'STOP_UNEXPECTED_STAGED_FILE' }
        if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse ":$Path")) { throw 'STOP_STAGED_BYTES_CHANGED' }
    }
    if ($Staged.Count -gt 0) {
        git -C $Repo commit -m $Message | Out-Host
        $Head=git -C $Repo rev-parse HEAD
        foreach ($Path in $Staged) {
            if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse "${Head}:$Path")) { throw 'STOP_COMMITTED_BYTES_CHANGED' }
        }
        git -C $Repo push origin "HEAD:refs/heads/$Branch" | Out-Host
    }
    $Head=git -C $Repo rev-parse HEAD
    foreach ($Name in $Files.Keys) {
        $Path="$Rel/$Name"
        if ((git -C $Repo hash-object --no-filters -- $Path) -cne (git -C $Repo rev-parse "${Head}:$Path")) { throw 'STOP_PUBLICATION_CONTENT_MISMATCH' }
    }
    if ($Head -cne (Get-RemoteHead)) { throw 'STOP_PUBLICATION_NOT_VERIFIED' }
    Write-Host "PUBLICATION_REMOTE_COMMIT=$Head" -ForegroundColor Green
}
function Invoke-Stage([string]$Mode,[string]$Ledger='') {
    $ArgList=@('-B','-E',(Join-Path $Kit 'dispatch441.py'),'--wp2',$WP2,'--download',$Download,'--stop-zip',$StopZip,'--mode',$Mode)
    if ($Mode -eq 'paid') { $ArgList+=@('--auth',$Auth,'--ledger',$Ledger) }
    $PSNativeCommandUseErrorActionPreference=$false
    & $Python @ArgList | Tee-Object -Variable OutputLines | Out-Host
    $ExitCode=$LASTEXITCODE
    $ResultLines=@($OutputLines | Where-Object { $_ -match '^SAFE_RESULT=.+ SHA256=[a-f0-9]{64}$' })
    if ($ResultLines.Count -ne 1 -or $ResultLines[0] -notmatch '^SAFE_RESULT=(.+) SHA256=([a-f0-9]{64})$') { throw 'STOP_MISSING_SAFE_RESULT' }
    $Path=$Matches[1];$Hash=$Matches[2]
    if ((Get-FileHash -LiteralPath $Path).Hash.ToLowerInvariant() -cne $Hash) { throw 'STOP_RESULT_HASH' }
    $Zip=[IO.Compression.ZipFile]::OpenRead($Path)
    try {
        $Entry=$Zip.GetEntry('REPORT.json');if ($null -eq $Entry) { throw 'STOP_REPORT_MISSING' }
        $Reader=[IO.StreamReader]::new($Entry.Open())
        try { $Report=$Reader.ReadToEnd() | ConvertFrom-Json -AsHashtable } finally { $Reader.Dispose() }
    } finally { $Zip.Dispose() }
    return @{Exit=$ExitCode;Path=$Path;Hash=$Hash;Report=$Report}
}
function Publish-Summary([hashtable]$Stage) {
    $Report=$Stage.Report
    # Public allowlist: no raw responses, credentials, request bodies, task IDs, local paths or evaluator data.
    $Safe=[ordered]@{safe_result_sha256=$Stage.Hash;execution_exit_code=$Stage.Exit}
    foreach ($Key in @('status','stop','phase','schedule','schedule_authorization','source_plan_sha256','source_seal_sha256','protocol_sha256','amendment_sha256','dispatch_plan_sha256','original_dispatch_plan_sha256','ledger_sha256','accepted_count','unsent_count','cumulative_attempt_locks','new_attempt_locks','http_200_count','http_429_count','known_cost_usd','unknown_cost_reserve_estimate_usd','remaining_after_reserve_usd','stage_wall_seconds','stage_cpu_seconds','measured_cooldown_seconds','resource_summary','all_attempt_transport_summary','planning_budget_usd','billing_complete','evaluation','confirmatory','human_review','automatic_retries','provider_fallback')) {
        if ($Report.ContainsKey($Key)) { $Safe[$Key]=$Report[$Key] }
    }
    $Name='REPORT_'+$Stage.Hash+'.json'
    $Tmp=Join-Path $Download $Name
    $Text=($Safe | ConvertTo-Json -Depth 30)+"`n"
    if (Test-Path -LiteralPath $Tmp) {
        if ([IO.File]::ReadAllText($Tmp) -cne $Text) { throw 'STOP_SUMMARY_EXISTS_DIFFERENT' }
    } else { [IO.File]::WriteAllText($Tmp,$Text,[Text.UTF8Encoding]::new($false)) }
    $Files=@{};$Files[$Name]=$Tmp
    Publish 'Record V44.1 controlled policy dispatch status and resource measurements' $Files
}
$Mutex=[Threading.Mutex]::new($false,'Local\T11_DJANGO_FRESH_V36_18_SIP');$Held=$false
try {
    try { $Held=$Mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $Held=$true }
    if (-not $Held) { throw 'STOP_CONCURRENT_RUN' }
    Assert-Git
    & $Python -B -E (Join-Path $Kit 'test441.py') $Original
    $Pre=Invoke-Stage 'preflight'
    if ($Pre.Exit -ne 0 -or $Pre.Report['status'] -cne 'READY_NOT_AUTHORIZED') {
        Write-Host "NO_PAID_CALLS: $($Pre.Report['status'])" -ForegroundColor Yellow
        Publish-Summary $Pre
        return
    }
    Write-Host 'Claude endpoint PASS. Qwen deferred. USD 10 cumulative across both blocks.' -ForegroundColor Yellow
    Write-Host 'Scheduling amendment requires researcher authorization.' -ForegroundColor Yellow
    if ((Read-Host "Type $Auth or ENTER to cancel") -cne $Auth) { return }
    $Files=@{}
    foreach ($Name in @('AMENDMENT.md','dispatch441.py','test441.py','RUN_V441.ps1','SHA256SUMS.txt')) { $Files[$Name]=Join-Path $Kit $Name }
    Publish 'Document V44.1 model-block schedule and preserve sealed repair requests' $Files
    Publish-Summary $Pre
    Write-Host 'OPENROUTER_API_KEY REQUIRED - ENTER LOCALLY, NEVER SHARE' -ForegroundColor Yellow
    $Secret=Read-Host 'Enter OpenRouter API Key (hidden)' -AsSecureString
    $Ptr=[IntPtr]::Zero
    try {
        $Ptr=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secret)
        $env:OPENROUTER_API_KEY=[Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr)
        if ([string]::IsNullOrWhiteSpace($env:OPENROUTER_API_KEY)) { throw 'STOP_EMPTY_KEY' }
        $Result=Invoke-Stage 'paid' $Pre.Report['ledger_sha256']
    } finally {
        Remove-Item Env:OPENROUTER_API_KEY -ErrorAction SilentlyContinue
        if ($Ptr -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr) }
        $Secret.Dispose()
        Write-Host 'OPENROUTER_KEY_REMOVED_FROM_PROCESS_ENV=YES' -ForegroundColor Green
    }
    Publish-Summary $Result
    if ($Result.Exit -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT_NO_AUTOMATIC_REPOST' }
} finally { if ($Held) {$Mutex.ReleaseMutex()};$Mutex.Dispose() }
