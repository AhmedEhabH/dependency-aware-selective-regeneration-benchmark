$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$Kit = $PSScriptRoot
$Python = 'D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
$Overlay = 'D:\WP2\kits\T11_DJ13658_LAST_VECTOR_MEMORY_RECOVERY_V5_20261124\dependency_overlay'
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY_ENVIRONMENT' }
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'STOP_PYTHON_MISSING' }
if (-not (Test-Path -LiteralPath $Overlay -PathType Container)) { throw 'STOP_OVERLAY_MISSING' }
foreach ($Line in Get-Content -LiteralPath (Join-Path $Kit 'SHA256SUMS.txt')) {
    if ($Line -notmatch '^([a-f0-9]{64})  ([a-zA-Z0-9_.-]+)$') { throw 'STOP_MANIFEST_FORMAT' }
    $Expected = $Matches[1]; $File = Join-Path $Kit $Matches[2]
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) { throw "STOP_FILE_DRIFT: $File" }
}
$Mutex = [System.Threading.Mutex]::new($false, 'Local\T11_DJANGO_V23_FIXED_COHORT_036c0b455326')
$Held = $false
$OldPath = $env:PYTHONPATH
try {
    $Held = $Mutex.WaitOne(0)
    if (-not $Held) { throw 'STOP_CONCURRENT_RUN' }
    $env:PYTHONPATH = $Overlay
    Write-Host 'V31 OFFLINE REUSE PLANNING: NO KEY, NO API, NO IMAGE PULL, NO BEHAVIORAL RERUN' -ForegroundColor Green
    & $Python -B (Join-Path $Kit 'test31.py')
    if ($LASTEXITCODE -ne 0) { throw 'STOP_SELFTEST' }
    & $Python -B (Join-Path $Kit 'plan31.py') --wp2 'D:\WP2' --download (Join-Path $HOME 'Downloads')
    if ($LASTEXITCODE -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT' }
} finally {
    $env:PYTHONPATH = $OldPath
    if ($Held) { $Mutex.ReleaseMutex() }
    $Mutex.Dispose()
}
