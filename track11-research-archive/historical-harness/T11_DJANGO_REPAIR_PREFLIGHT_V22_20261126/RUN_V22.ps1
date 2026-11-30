$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$Kit=$PSScriptRoot
$Python='D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY_ENVIRONMENT' }
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'STOP_PYTHON_MISSING' }
foreach ($Line in Get-Content -LiteralPath (Join-Path $Kit 'SHA256SUMS.txt')) {
    if ($Line -notmatch '^([a-f0-9]{64})  ([a-zA-Z0-9_.-]+)$') { throw 'STOP_MANIFEST_FORMAT' }
    $Expected=$Matches[1]; $File=Join-Path $Kit $Matches[2]
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) { throw "STOP_FILE_DRIFT: $File" }
}
& $Python -B (Join-Path $Kit 'test22.py')
if ($LASTEXITCODE -ne 0) { throw 'STOP_SELFTEST' }
Write-Host 'NO MODEL API CALLS. Public Docker image pulls if missing; tests network-none.' -ForegroundColor Cyan
Write-Host '40 non-oracle request seals before gold read; 20 oracle seals; 20 parent/reference controls planned.' -ForegroundColor Cyan
& $Python -B (Join-Path $Kit 'run22.py') --wp2 'D:\WP2' --download (Join-Path $HOME 'Downloads')
if ($LASTEXITCODE -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT' }
