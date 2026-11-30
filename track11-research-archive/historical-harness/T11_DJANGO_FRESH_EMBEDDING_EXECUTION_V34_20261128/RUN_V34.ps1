$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$Kit = $PSScriptRoot
$Python = 'D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
$Root = 'D:\WP2'
$Download = Join-Path $HOME 'Downloads'
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY_ENVIRONMENT' }
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'STOP_PYTHON_MISSING' }
foreach ($Line in Get-Content -LiteralPath (Join-Path $Kit 'SHA256SUMS.txt')) {
    if ($Line -notmatch '^([a-f0-9]{64})  ([a-zA-Z0-9_.-]+)$') { throw 'STOP_MANIFEST_FORMAT' }
    $Expected = $Matches[1]; $File = Join-Path $Kit $Matches[2]
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) { throw 'STOP_FILE_DRIFT' }
}
$Mutex = [System.Threading.Mutex]::new($false, 'Local\T11_DJANGO_V23_FIXED_COHORT_036c0b455326')
$Held = $false
try {
    $Held = $Mutex.WaitOne(0)
    if (-not $Held) { throw 'STOP_CONCURRENT_RUN' }
    Write-Host 'V34 OFFLINE PREFLIGHT FIRST - NO KEY' -ForegroundColor Green
    & $Python -E -s -B (Join-Path $Kit 'test34.py')
    if ($LASTEXITCODE -ne 0) { throw 'STOP_SELFTEST' }
    & $Python -E -s -B (Join-Path $Kit 'run34.py') --wp2 $Root --download $Download
    if ($LASTEXITCODE -ne 0) { throw 'STOP_PREFLIGHT_REVIEW_NO_PAID_POST' }
    Write-Host 'PAID EMBEDDINGS ONLY: up to 204 exact sealed requests; no retries, no SIP, no repair.' -ForegroundColor Yellow
    Write-Host 'Historical estimate USD 0.02398012; planning budget USD 0.10, NOT a guaranteed invoice cap.' -ForegroundColor Yellow
    $Auth = Read-Host 'Type AUTHORIZE_V34_204_SEALED_EMBEDDINGS_ONLY to approve USD 0.10 planning budget, or ENTER to stop'
    if ($Auth -cne 'AUTHORIZE_V34_204_SEALED_EMBEDDINGS_ONLY') { return }
    Write-Host 'OPENROUTER API KEY REQUIRED - enter locally, hidden; never paste into chat.' -ForegroundColor Yellow
    $Secret = Read-Host 'Enter OpenRouter API key (hidden)' -AsSecureString
    $Ptr = [IntPtr]::Zero
    try {
        $Ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secret)
        $env:OPENROUTER_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr)
        if ([string]::IsNullOrWhiteSpace($env:OPENROUTER_API_KEY)) { throw 'STOP_EMPTY_KEY' }
        & $Python -E -s -B (Join-Path $Kit 'run34.py') --wp2 $Root --download $Download --execute --authorization $Auth --budget '0.10'
        $Code = $LASTEXITCODE
    } finally {
        Remove-Item Env:OPENROUTER_API_KEY -ErrorAction SilentlyContinue
        if ($Ptr -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr) }
        $Secret.Dispose()
        Write-Host 'OPENROUTER_KEY_REMOVED_FROM_PROCESS_ENV=YES' -ForegroundColor Green
    }
    if ($Code -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT_NO_AUTOMATIC_REPOST' }
} finally {
    if ($Held) { $Mutex.ReleaseMutex() }
    $Mutex.Dispose()
}
