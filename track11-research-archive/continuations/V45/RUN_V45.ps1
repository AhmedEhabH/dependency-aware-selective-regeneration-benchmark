$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference=$true
$Kit=$PSScriptRoot
$WP2='D:\WP2'
$V41=Join-Path $WP2 'kits\T11_DJANGO_FRESH_BEHAVIORAL_EVAL_V41_20261129'
$Python=Join-Path $WP2 'kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
$Download=Join-Path $HOME 'Downloads'
$Repo=Join-Path $WP2 'research\track11-public-evidence-20261130'
$Branch='research/track-1-1-public-evidence-20261130'
$Base='8f376daf98409a47eedae0dde59d46f4510a75bb'
$Url='https://github.com/AhmedEhabH/dependency-aware-selective-regeneration-benchmark.git'
$Rel='track11-research-archive/continuations/V45'
$Target=Join-Path $Repo $Rel
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY_ENVIRONMENT' }
foreach ($Line in Get-Content -LiteralPath (Join-Path $Kit 'SHA256SUMS.txt')) {
    if ($Line -notmatch '^([a-f0-9]{64})  ([a-zA-Z0-9_.-]+)$') { throw 'STOP_MANIFEST_FORMAT' }
    $Expected=$Matches[1]; $File=Join-Path $Kit $Matches[2]
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) { throw 'STOP_KIT_DRIFT' }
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
$Mutex=[Threading.Mutex]::new($false,'Local\T11_DJANGO_FRESH_V36_18_SIP');$Held=$false
$Watch=[Diagnostics.Stopwatch]::StartNew()
try {
    try { $Held=$Mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $Held=$true }
    if (-not $Held) { throw 'STOP_CONCURRENT_RUN' }
    Assert-Git
    # Verify dependency bytes before executing imported code, including self-tests.
    foreach ($Dep in @(@{Name='T11_DJANGO_FRESH_BEHAVIORAL_EVAL_V41_20261129';Hash='c5ddc56c5b1787441a3fa1f304ef5e8c83473233ea01a95b1040d6d5f5b1a1c6'},@{Name='T11_DJANGO_CONTROLLED_POLICY_DISPATCH_V44_20261130';Hash='074d25a05127653eba5b0601d0878e85e85b6f37420f6fadf3cf71343f955256'})) {
        $Dir=Join-Path "$WP2\kits" $Dep.Name
        $Manifest=Join-Path $Dir 'SHA256SUMS.txt'
        if ((Get-FileHash -LiteralPath $Manifest -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Dep.Hash) { throw 'STOP_DEPENDENCY_MANIFEST' }
        foreach ($Line in Get-Content -LiteralPath $Manifest) {
            if ($Line -notmatch '^([a-f0-9]{64})  ([a-zA-Z0-9_.-]+)$') { throw 'STOP_MANIFEST_FORMAT' }
            $Expected=$Matches[1];$File=Join-Path $Dir $Matches[2]
            if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) { throw 'STOP_DEPENDENCY_DRIFT' }
        }
    }
    Write-Host 'V45 OFFLINE MODEL EVALUATION - NO API KEY OR PAID CALLS' -ForegroundColor Green
    & $Python -B -E (Join-Path $Kit 'test45.py') $V41
    $Files=@{}
    foreach ($Name in @('PROTOCOL.md','parse45.py','eval45.py','test45.py','RUN_V45.ps1','SHA256SUMS.txt')) { $Files[$Name]=Join-Path $Kit $Name }
    Publish 'Freeze V45 offline controlled-policy evaluation protocol and implementation' $Files
    $PSNativeCommandUseErrorActionPreference=$false
    & $Python -B -E (Join-Path $Kit 'eval45.py') --wp2 $WP2 --download $Download | Tee-Object -Variable OutputLines | Out-Host
    $ExitCode=$LASTEXITCODE
    $PSNativeCommandUseErrorActionPreference=$true
    $ResultLines=@($OutputLines | Where-Object { $_ -match '^SAFE_RESULT=.+ SHA256=[a-f0-9]{64}$' })
    if ($ResultLines.Count -ne 1 -or $ResultLines[0] -notmatch '^SAFE_RESULT=(.+) SHA256=([a-f0-9]{64})$') { throw 'STOP_MISSING_SAFE_RESULT' }
    $Path=$Matches[1];$Hash=$Matches[2]
    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Hash) { throw 'STOP_RESULT_HASH' }
    $Zip=[IO.Compression.ZipFile]::OpenRead($Path)
    try {
        $Entry=$Zip.GetEntry('REPORT.json');if ($null -eq $Entry) { throw 'STOP_REPORT_MISSING' }
        $Reader=[IO.StreamReader]::new($Entry.Open())
        try { $Report=$Reader.ReadToEnd() | ConvertFrom-Json -AsHashtable } finally { $Reader.Dispose() }
    } finally { $Zip.Dispose() }
    $Safe=[ordered]@{safe_result_sha256=$Hash;execution_exit_code=$ExitCode}
    foreach ($Key in @('status','source_sha256','source_ledger_sha256','assigned','terminal_count','graded_count','summary','checkpoint_reused','stage_wall_seconds','stage_client_cpu_seconds','client_process_resources','new_model_posts','new_repair_posts','new_embedding_posts','new_sip_posts','qwen_deferred','admission','confirmatory','human_review','native_unrestricted_implemented','preflight_verified')) { if ($Report.ContainsKey($Key)) { $Safe[$Key]=$Report[$Key] } }
    # Exclude private paths and unknown error text from public data.
    $Name='REPORT_'+$Hash+'.json';$Tmp=Join-Path $Download $Name
    $Text=($Safe | ConvertTo-Json -Depth 30)+"`n"
    if (Test-Path -LiteralPath $Tmp) { if ([IO.File]::ReadAllText($Tmp) -cne $Text) { throw 'STOP_SUMMARY_EXISTS_DIFFERENT' } } else { [IO.File]::WriteAllText($Tmp,$Text,[Text.UTF8Encoding]::new($false)) }
    $Files=@{};$Files[$Name]=$Tmp
    Publish 'Record V45 controlled-policy behavioral evaluation and resource measurements' $Files
    if ($ExitCode -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT_NO_AUTOMATIC_RERUN' }
} finally { if ($Held) { $Mutex.ReleaseMutex() };$Mutex.Dispose();$Watch.Stop();Write-Host ('POWERSHELL_WALL_SECONDS='+$Watch.Elapsed.TotalSeconds) }
