$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$Python = 'D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY_ENVIRONMENT' }
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'STOP_PYTHON_MISSING' }
Write-Host 'OFFLINE REVIEW GATE - NO API, NO DOCKER, NO MODEL POSTS' -ForegroundColor Green
& $Python -B (Join-Path $PSScriptRoot 'test32.py')
if ($LASTEXITCODE -ne 0) { throw 'STOP_SELFTEST' }
& $Python -B (Join-Path $PSScriptRoot 'gate32.py') --wp2 'D:\WP2' --download (Join-Path $HOME 'Downloads')
if ($LASTEXITCODE -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT' }
