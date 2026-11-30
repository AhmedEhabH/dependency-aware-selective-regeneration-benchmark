$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$Kit = $PSScriptRoot
$Python = 'D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
$Root = 'D:\WP2'
$Download = Join-Path $HOME 'Downloads'
if ($env:OPENROUTER_API_KEY) { throw 'STOP_EXISTING_API_KEY_ENVIRONMENT' }
& $Python -B (Join-Path $Kit 'test_recover.py')
if ($LASTEXITCODE -ne 0) { throw 'STOP_SELFTEST' }
& $Python -B (Join-Path $Kit 'recover.py') --wp2 $Root --download $Download | Tee-Object -Variable Lines
if ($LASTEXITCODE -ne 0) { throw 'STOP_RECOVERY_PREFLIGHT' }
$NextLines = @($Lines | Where-Object { $_ -match '^NEXT_GROUP=(C\d{4}|Q\d{2}|NONE)$' })
if ($NextLines.Count -ne 1) { throw 'STOP_NEXT_GROUP_UNKNOWN' }
$Next = $NextLines[0].Substring(11)
if ($Next -eq 'NONE') { Write-Host 'ALL GROUPS ALREADY ACCEPTED; no POST needed.' -ForegroundColor Green; return }
Write-Host "Next group: $Next. Only an HTTP 429 rejection can be explicitly retried; accepted groups never repeated." -ForegroundColor Yellow
Write-Host 'Original total budget: USD 0.25; known costs plus local guarded estimates only, not a guaranteed bill cap.' -ForegroundColor Yellow
$Auth = Read-Host 'Type AUTHORIZE_V19_1_429_RECOVERY or ENTER to cancel'
if ($Auth -cne 'AUTHORIZE_V19_1_429_RECOVERY') { return }
Write-Host 'OPENROUTER API KEY REQUIRED - new authorized attempt, no automatic retry or fallback' -ForegroundColor Yellow
$Secret = Read-Host 'Enter OpenRouter API Key (hidden)' -AsSecureString
$Ptr = [IntPtr]::Zero
try {
    $Ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secret)
    $env:OPENROUTER_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr)
    if ([string]::IsNullOrWhiteSpace($env:OPENROUTER_API_KEY)) { throw 'STOP_EMPTY_KEY' }
    Write-Host 'Cooldown: 60 seconds before the next request; 8 seconds between accepted requests.' -ForegroundColor Yellow
    Start-Sleep -Seconds 60
    & $Python -B (Join-Path $Kit 'recover.py') --wp2 $Root --download $Download --execute --auth $Auth --expected-next $Next --budget 0.25
    $Code = $LASTEXITCODE
} finally {
    Remove-Item Env:OPENROUTER_API_KEY -ErrorAction SilentlyContinue
    if ($Ptr -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr) }
    $Secret.Dispose()
    Write-Host 'OPENROUTER_KEY_REMOVED_FROM_PROCESS_ENV=YES' -ForegroundColor Green
}
if ($Code -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT_NO_AUTOMATIC_REPOST' }
