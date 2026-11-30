$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$Kit = $PSScriptRoot
$Python = 'D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
$Root = 'D:\WP2'
$Download = Join-Path $HOME 'Downloads'
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY_ENVIRONMENT' }
& $Python -B (Join-Path $Kit 'test_resume.py')
if ($LASTEXITCODE -ne 0) { throw 'STOP_SELFTEST' }
& $Python -B (Join-Path $Kit 'resume19_3.py') --wp2 $Root --download $Download | Tee-Object -Variable Lines
if ($LASTEXITCODE -ne 0) { throw 'STOP_RECOVERY_PREFLIGHT' }
$NextLines = @($Lines | Where-Object { $_ -match '^NEXT_GROUP=(C\d{4}|Q\d{2}|NONE)$' })
$LedgerLines = @($Lines | Where-Object { $_ -match '^LEDGER_SHA256=[a-f0-9]{64}$' })
if ($NextLines.Count -ne 1 -or $LedgerLines.Count -ne 1) { throw 'STOP_PREFLIGHT_OUTPUT' }
$Next = $NextLines[0].Substring(11)
$Ledger = $LedgerLines[0].Substring(14)
if ($Next -eq 'NONE') { Write-Host 'No unsent groups remain. Review safe report; no POST needed.' -ForegroundColor Green; return }
Write-Host "Next unsent group: $Next. All previously attempted groups are excluded." -ForegroundColor Yellow
Write-Host 'Original total budget: USD 0.25. C0166 remains quarantined. No retry or fallback; unknown failed-attempt costs reserved by estimate, not a guaranteed bill cap.' -ForegroundColor Yellow
$Auth = Read-Host 'Type AUTHORIZE_V19_3_UNSENT_ONLY_KEEP_504_BLOCKED or ENTER to cancel'
if ($Auth -cne 'AUTHORIZE_V19_3_UNSENT_ONLY_KEEP_504_BLOCKED') { return }
Write-Host 'OPENROUTER API KEY REQUIRED - unsent groups only' -ForegroundColor Yellow
$Secret = Read-Host 'Enter OpenRouter API Key (hidden)' -AsSecureString
$Ptr = [IntPtr]::Zero
try {
    $Ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secret)
    $env:OPENROUTER_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr)
    if ([string]::IsNullOrWhiteSpace($env:OPENROUTER_API_KEY)) { throw 'STOP_EMPTY_KEY' }
    & $Python -B (Join-Path $Kit 'resume19_3.py') --wp2 $Root --download $Download --execute --auth $Auth --ledger $Ledger
    $Code = $LASTEXITCODE
} finally {
    Remove-Item Env:OPENROUTER_API_KEY -ErrorAction SilentlyContinue
    if ($Ptr -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr) }
    $Secret.Dispose()
    Write-Host 'OPENROUTER_KEY_REMOVED_FROM_PROCESS_ENV=YES' -ForegroundColor Green
}
if ($Code -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT_NO_AUTOMATIC_REPOST' }
