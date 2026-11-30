param([switch]$OfflineOnly)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$Kit=$PSScriptRoot
$Python='D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
$Overlay='D:\WP2\kits\T11_DJ13658_LAST_VECTOR_MEMORY_RECOVERY_V5_20261124\dependency_overlay'
$Root='D:\WP2'
$Download=Join-Path $HOME 'Downloads'
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY_ENVIRONMENT' }
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'STOP_PYTHON_MISSING' }
if (-not (Test-Path -LiteralPath $Overlay -PathType Container)) { throw 'STOP_OVERLAY_MISSING' }
foreach ($Line in Get-Content -LiteralPath (Join-Path $Kit 'SHA256SUMS.txt')) {
    if ($Line -notmatch '^([a-f0-9]{64})  ([a-zA-Z0-9_.-]+)$') { throw 'STOP_MANIFEST_FORMAT' }
    $Expected=$Matches[1]; $File=Join-Path $Kit $Matches[2]
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) { throw "STOP_FILE_DRIFT: $File" }
}
$OldPath=$env:PYTHONPATH
try {
    $env:PYTHONPATH=$Overlay
    & $Python -B (Join-Path $Kit 'test21.py')
    if ($LASTEXITCODE -ne 0) { throw 'STOP_SELFTEST' }
    $Code=0
    if (-not $OfflineOnly) {
        & $Python -B (Join-Path $Kit 'run21.py') --wp2 $Root --download $Download --mode preflight | Tee-Object -Variable Lines
        if ($LASTEXITCODE -ne 0) { throw 'STOP_PREFLIGHT' }
        $Count=@($Lines | Where-Object { $_ -match '^UNSENT_COUNT=\d+$' })
        $Ledger=@($Lines | Where-Object { $_ -match '^LEDGER_SHA256=[a-f0-9]{64}$' })
        if ($Count.Count -ne 1 -or $Ledger.Count -ne 1) { throw 'STOP_PREFLIGHT_OUTPUT' }
        if ([int]($Count[0].Substring(13)) -gt 0) {
            Write-Host 'SIP only: maximum 10 original frozen requests over this lineage. Separate USD 0.50 estimated local budget; actual billing is not guaranteed.' -ForegroundColor Yellow
            $Auth=Read-Host 'Type AUTHORIZE_V21_TEN_FROZEN_SIP_MAX_NO_REPLAY or ENTER to cancel'
            if ($Auth -cne 'AUTHORIZE_V21_TEN_FROZEN_SIP_MAX_NO_REPLAY') { return }
            Write-Host 'OPENROUTER API KEY REQUIRED - no automatic retries or fallback' -ForegroundColor Yellow
            $Secret=Read-Host 'Enter OpenRouter API Key (hidden)' -AsSecureString
            $Ptr=[IntPtr]::Zero
            try {
                $Ptr=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secret)
                $env:OPENROUTER_API_KEY=[Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr)
                if ([string]::IsNullOrWhiteSpace($env:OPENROUTER_API_KEY)) { throw 'STOP_EMPTY_KEY' }
                & $Python -B (Join-Path $Kit 'run21.py') --wp2 $Root --download $Download --mode paid --auth $Auth --ledger ($Ledger[0].Substring(14))
                $Code=$LASTEXITCODE
            } finally {
                Remove-Item Env:OPENROUTER_API_KEY -ErrorAction SilentlyContinue
                if ($Ptr -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr) }
                $Secret.Dispose()
                Write-Host 'OPENROUTER_KEY_REMOVED_FROM_PROCESS_ENV=YES' -ForegroundColor Green
            }
        }
    }
    & $Python -B (Join-Path $Kit 'run21.py') --wp2 $Root --download $Download --mode finalize
    if ($LASTEXITCODE -ne 0 -or $Code -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT_NO_AUTOMATIC_REPOST' }
} finally { $env:PYTHONPATH=$OldPath }
