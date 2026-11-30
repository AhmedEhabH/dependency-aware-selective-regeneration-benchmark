$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference=$true
$Kit=$PSScriptRoot
$Python='D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY_ENVIRONMENT' }
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'STOP_PYTHON_MISSING' }
foreach ($Line in Get-Content -LiteralPath (Join-Path $Kit 'SHA256SUMS.txt')) {
    if ($Line -notmatch '^([a-f0-9]{64})  ([a-zA-Z0-9_.-]+)$') { throw 'STOP_MANIFEST_FORMAT' }
    $Expected=$Matches[1]; $File=Join-Path $Kit $Matches[2]
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) { throw "STOP_FILE_DRIFT: $File" }
}
$Mutex=[System.Threading.Mutex]::new($false,'Local\T11_DJANGO_FRESH_V36_18_SIP')
$Held=$false; $Watch=[System.Diagnostics.Stopwatch]::StartNew()
try {
    try { $Held=$Mutex.WaitOne(0) } catch [System.Threading.AbandonedMutexException] { $Held=$true }
    if (-not $Held) { throw 'STOP_CONCURRENT_RUN' }
    Write-Host 'V41 OFFLINE ONLY - NO API KEY, NO IMAGE PULL, NO PAID CALLS' -ForegroundColor Green
    & $Python -B -E (Join-Path $Kit 'test41.py')
    if ($LASTEXITCODE -ne 0) { throw 'STOP_SELFTEST' }
    & $Python -B -E (Join-Path $Kit 'eval41.py') --wp2 'D:\WP2' --download (Join-Path $HOME 'Downloads')
    if ($LASTEXITCODE -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT_NO_AUTOMATIC_RERUN' }
} finally {
    if ($Held) { $Mutex.ReleaseMutex() }
    $Mutex.Dispose(); $Watch.Stop()
    Write-Host ('POWERSHELL_WALL_SECONDS='+$Watch.Elapsed.TotalSeconds)
}
