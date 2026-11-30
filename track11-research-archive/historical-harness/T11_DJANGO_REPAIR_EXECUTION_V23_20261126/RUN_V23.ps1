$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$Kit = $PSScriptRoot
$Python = 'D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY_ENVIRONMENT' }
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'STOP_PYTHON_MISSING' }
foreach ($Line in Get-Content -LiteralPath (Join-Path $Kit 'SHA256SUMS.txt')) {
    if ($Line -notmatch '^([a-f0-9]{64})  ([a-zA-Z0-9_.-]+)$') { throw 'STOP_MANIFEST_FORMAT' }
    $Expected = $Matches[1]; $File = Join-Path $Kit $Matches[2]
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) { throw "STOP_FILE_DRIFT: $File" }
}
$Mutex = [System.Threading.Mutex]::new($false, 'Local\T11_DJANGO_V23_FIXED_COHORT_036c0b455326')
$Held = $false
try {
    $Held = $Mutex.WaitOne(0)
    if (-not $Held) { throw 'STOP_CONCURRENT_RUN' }
    & $Python -B (Join-Path $Kit 'test23.py')
    if ($LASTEXITCODE -ne 0) { throw 'STOP_SELFTEST' }
    $Run = Join-Path $Kit 'run23.py'
    $Common = @('--wp2','D:\WP2','--download',(Join-Path $HOME 'Downloads'))
    $Pre = @(& $Python -B $Run preflight @Common)
    $Code = $LASTEXITCODE
    $Pre | ForEach-Object { Write-Host $_ }
    if ($Code -ne 0) { throw 'STOP_PREFLIGHT_REVIEW' }
    $CountLine = @($Pre | Where-Object { $_ -match '^UNSENT_COUNT=\d+$' })
    $LedgerLine = @($Pre | Where-Object { $_ -match '^LEDGER_SHA256=[a-f0-9]{64}$' })
    $GuardLine = @($Pre | Where-Object { $_ -match '^GUARD_TOTAL_USD=\d+(\.\d+)?$' })
    if ($CountLine.Count -ne 1 -or $LedgerLine.Count -ne 1 -or $GuardLine.Count -ne 1) { throw 'STOP_PREFLIGHT_OUTPUT' }
    $Count = [int]($CountLine[0].Split('=')[1]); $Ledger = $LedgerLine[0].Split('=')[1]; $Guard = [decimal]::Parse($GuardLine[0].Split('=')[1], [Globalization.CultureInfo]::InvariantCulture)
    if ($Count -gt 0) {
        Write-Host "Unsent sealed requests: $Count (max 60 across lineage; 40 non-oracle before 20 oracle)." -ForegroundColor Cyan
        Write-Host "Guard estimate including prior known costs/reserves: USD $Guard; not a guaranteed bill cap." -ForegroundColor Yellow
        $Budget = Read-Host 'Enter total REPAIR budget in USD (e.g. 12.00), or ENTER to stop'
        if (-not $Budget) { return }
        if ($Budget -notmatch '^\d+(\.\d{1,8})?$') { throw 'STOP_INVALID_BUDGET' }
        if ([decimal]::Parse($Budget,[Globalization.CultureInfo]::InvariantCulture) -lt $Guard) { throw 'STOP_BUDGET_BELOW_GUARD' }
        Write-Host 'Original sealed Qwen and Claude requests only; any prior lock is never replayed. Identical bodies in different arms are independent assigned attempts.' -ForegroundColor Yellow
        $Auth = Read-Host 'Type AUTHORIZE_V23_SEALED_REPAIRS_NO_REPLAY or ENTER to cancel'
        if ($Auth -cne 'AUTHORIZE_V23_SEALED_REPAIRS_NO_REPLAY') { return }
        Write-Host 'OPENROUTER API KEY REQUIRED - hidden input; no automatic retry or fallback' -ForegroundColor Yellow
        $Secret = Read-Host 'Enter OpenRouter API Key (hidden)' -AsSecureString
        $Ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secret)
        try {
            $env:OPENROUTER_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr)
            if (-not $env:OPENROUTER_API_KEY) { throw 'STOP_EMPTY_KEY' }
            & $Python -B $Run dispatch @Common --budget $Budget --expect-ledger $Ledger
            $Code = $LASTEXITCODE
        } finally {
            Remove-Item Env:OPENROUTER_API_KEY -ErrorAction SilentlyContinue
            [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr)
            $Secret.Dispose()
            Write-Host 'OPENROUTER_KEY_REMOVED_FROM_PROCESS_ENV=YES' -ForegroundColor Green
        }
        if ($Code -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT_NO_AUTOMATIC_REPOST' }
    }
    Write-Host 'OFFLINE PARSE + BEHAVIORAL EVALUATION. NO API KEY. NO MODEL CALLS.' -ForegroundColor Green
    & $Python -B $Run finish @Common
    if ($LASTEXITCODE -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT' }
} finally {
    if ($Held) { $Mutex.ReleaseMutex() }
    $Mutex.Dispose()
}
