[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$Kit = $PSScriptRoot
$Python = 'D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
$Root = 'D:\WP2'
$Download = Join-Path $HOME 'Downloads'
$Base = Join-Path $Root 'audit_results\T11_DJANGO_EMBEDDING_EXECUTION_V19_20261126\sealed_6524e87aad24'
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY_ENVIRONMENT: use a clean shell' }
& $Python -B (Join-Path $Kit 'test19.py')
if ($LASTEXITCODE -ne 0) { throw 'STOP_SELFTEST' }
& $Python -B (Join-Path $Kit 'run19.py') --wp2 $Root --download $Download
if ($LASTEXITCODE -ne 0) { throw 'STOP_PREFLIGHT_REVIEW_NO_PAID_POST' }
$Seal = Join-Path $Base 'SEALED_PLAN.json'
$SealHash = (Get-FileHash -LiteralPath $Seal -Algorithm SHA256).Hash.ToLowerInvariant()
$Plan = Get-Content -Raw -LiteralPath $Seal | ConvertFrom-Json
Write-Host "SEALED_SHA256=$SealHash" -ForegroundColor Green
Write-Host "Planned total POSTs: $($Plan.total_calls) (accepted groups never repeated)" -ForegroundColor Yellow
Write-Host "Local token estimate: $($Plan.local_tokens_total)" -ForegroundColor Yellow
Write-Host "Estimated API cost: USD $($Plan.estimate_usd_at_0_01_per_million) (not a guaranteed bill cap)" -ForegroundColor Yellow
Write-Host 'Development-only cohort; not confirmatory. No SIP or repair calls.' -ForegroundColor Yellow
$Budget = Read-Host 'Enter total embedding budget in USD (including already accepted groups), or ENTER to stop'
if ([string]::IsNullOrWhiteSpace($Budget)) { return }
if ($Budget -notmatch '^\d+(\.\d+)?$' -or [decimal]::Parse($Budget,[Globalization.CultureInfo]::InvariantCulture) -le 0) { throw 'STOP_INVALID_BUDGET' }
$Auth = Read-Host 'Type AUTHORIZE_V19_DEVELOPMENT_EMBEDDINGS or ENTER to cancel'
if ($Auth -cne 'AUTHORIZE_V19_DEVELOPMENT_EMBEDDINGS') { return }
Write-Host 'OPENROUTER API KEY REQUIRED - no automatic retries or fallback' -ForegroundColor Yellow
$Secret = Read-Host 'Enter OpenRouter API Key (hidden)' -AsSecureString
$Ptr = [IntPtr]::Zero
try {
    $Ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secret)
    $env:OPENROUTER_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr)
    if ([string]::IsNullOrWhiteSpace($env:OPENROUTER_API_KEY)) { throw 'STOP_EMPTY_KEY' }
    & $Python -B (Join-Path $Kit 'run19.py') --wp2 $Root --download $Download --execute --authorized $Auth --seal-sha $SealHash --budget $Budget
    $Code = $LASTEXITCODE
} finally {
    Remove-Item Env:OPENROUTER_API_KEY -ErrorAction SilentlyContinue
    if ($Ptr -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr) }
    $Secret.Dispose()
    Write-Host 'OPENROUTER_KEY_REMOVED_FROM_PROCESS_ENV=YES' -ForegroundColor Green
}
if ($Code -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT_NO_AUTOMATIC_REPOST' }
