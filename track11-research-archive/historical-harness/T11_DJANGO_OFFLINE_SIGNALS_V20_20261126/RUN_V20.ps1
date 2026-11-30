$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$Kit=$PSScriptRoot
$Python='D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
$Overlay='D:\WP2\kits\T11_DJ13658_LAST_VECTOR_MEMORY_RECOVERY_V5_20261124\dependency_overlay'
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
    Write-Host 'V20 OFFLINE ONLY - ZERO API POSTS - NO KEY REQUIRED' -ForegroundColor Green
    & $Python -B (Join-Path $Kit 'test20.py')
    if ($LASTEXITCODE -ne 0) { throw 'STOP_OFFLINE_TESTS' }
    & $Python -B (Join-Path $Kit 'offline20.py') --wp2 'D:\WP2' --download (Join-Path $HOME 'Downloads')
    if ($LASTEXITCODE -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT' }
} finally { $env:PYTHONPATH=$OldPath }
