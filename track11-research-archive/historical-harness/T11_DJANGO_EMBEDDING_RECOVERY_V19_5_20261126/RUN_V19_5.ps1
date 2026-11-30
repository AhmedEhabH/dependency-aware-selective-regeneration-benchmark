$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$Kit = $PSScriptRoot
$Python = 'D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
$Root = 'D:\WP2'
$Download = Join-Path $HOME 'Downloads'
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY_ENVIRONMENT' }
& $Python -B (Join-Path $Kit 'test_finish504.py')
if ($LASTEXITCODE -ne 0) { throw 'STOP_SELFTEST' }
& $Python -B (Join-Path $Kit 'finish504.py') --wp2 $Root --download $Download | Tee-Object -Variable Lines
if ($LASTEXITCODE -ne 0) { throw 'STOP_PREFLIGHT_REVIEW_NO_REPLAY' }
$Count = @($Lines | Where-Object { $_ -ceq 'ELIGIBLE_COUNT=1' })
$Ledger = @($Lines | Where-Object { $_ -match '^LEDGER_SHA256=[a-f0-9]{64}$' })
if ($Count.Count -eq 0 -and $Ledger.Count -eq 0) { Write-Host 'No new POST authorized. Review safe report.' -ForegroundColor Green; return }
if ($Count.Count -ne 1 -or $Ledger.Count -ne 1) { throw 'STOP_PREFLIGHT_OUTPUT' }
Write-Host 'C0166 only. Previous HTTP 504 may have been billed. New attempt may incur an additional charge.' -ForegroundColor Yellow
Write-Host 'Local estimated additional cost: USD 0.00012167; original budget USD 0.25. Billing remains unresolved.' -ForegroundColor Yellow
$Auth = Read-Host 'Type AUTHORIZE_C0166_ONE_RETRY_POSSIBLE_DUPLICATE_CHARGE or ENTER to cancel'
if ($Auth -cne 'AUTHORIZE_C0166_ONE_RETRY_POSSIBLE_DUPLICATE_CHARGE') { return }
Write-Host 'OPENROUTER API KEY REQUIRED - one expressly authorized retry only' -ForegroundColor Yellow
$Secret = Read-Host 'Enter OpenRouter API Key (hidden)' -AsSecureString
$Ptr = [IntPtr]::Zero
try {
    $Ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secret)
    $env:OPENROUTER_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr)
    if ([string]::IsNullOrWhiteSpace($env:OPENROUTER_API_KEY)) { throw 'STOP_EMPTY_KEY' }
    & $Python -B (Join-Path $Kit 'finish504.py') --wp2 $Root --download $Download --execute --auth $Auth --ledger ($Ledger[0].Substring(14))
    $Code = $LASTEXITCODE
} finally {
    Remove-Item Env:OPENROUTER_API_KEY -ErrorAction SilentlyContinue
    if ($Ptr -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr) }
    $Secret.Dispose()
    Write-Host 'OPENROUTER_KEY_REMOVED_FROM_PROCESS_ENV=YES' -ForegroundColor Green
}
if ($Code -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT_NO_AUTOMATIC_REPOST' }
