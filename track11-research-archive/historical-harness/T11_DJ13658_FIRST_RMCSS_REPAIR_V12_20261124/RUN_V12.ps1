param([switch]$Execute)
& {
    $ErrorActionPreference = 'Stop'
    $PSNativeCommandUseErrorActionPreference = $false
    Set-StrictMode -Version Latest
    $Kit = $PSScriptRoot
    foreach ($Line in Get-Content -LiteralPath (Join-Path $Kit 'SHA256SUMS.txt')) {
        if ($Line -notmatch '^([a-f0-9]{64})  ([a-zA-Z0-9_.-]+)$') { throw 'STOP_MANIFEST_FORMAT' }
        $Expected = $Matches[1]; $File = Join-Path $Kit $Matches[2]
        if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) { throw 'STOP_KIT_DRIFT' }
    }
    $Python = 'D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'STOP_PYTHON_MISSING' }
    $ArgsBase = @('-B', (Join-Path $Kit 'run_v12.py'), '--wp2', 'D:\WP2', '--download', (Join-Path $HOME 'Downloads'))
    $Lock = 'D:\WP2\audit_results\T11_DJ13658_FIRST_RMCSS_REPAIR_V12_20261124\ATTEMPT_LOCK.json'
    Remove-Item Env:\OPENROUTER_API_KEY -ErrorAction SilentlyContinue
    & $Python -B (Join-Path $Kit 'test_v12.py')
    if ($LASTEXITCODE -ne 0) { throw 'STOP_OFFLINE_TESTS' }
    & $Python @ArgsBase preflight
    if ($LASTEXITCODE -ne 0) { throw 'STOP_PREFLIGHT' }
    if (-not (Test-Path -LiteralPath $Lock)) {
        if (-not $Execute) { Write-Host 'PREFLIGHT_ONLY_NO_MODEL_POST' -ForegroundColor Green; return }
        Write-Host 'OPENROUTER API KEY REQUIRED — EXACTLY ONE QWEN REPAIR POST, NO RETRY' -ForegroundColor Yellow
        $Auth = Read-Host 'Type AUTHORIZE_V12_ONE_RMCSS_QWEN_REPAIR_POST or ENTER to cancel'
        if ($Auth -cne 'AUTHORIZE_V12_ONE_RMCSS_QWEN_REPAIR_POST') { throw 'STOP_NOT_AUTHORIZED' }
        $Secure = Read-Host 'Enter OpenRouter API Key (hidden)' -AsSecureString
        $Bstr = [IntPtr]::Zero
        try {
            $Bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secure)
            $env:OPENROUTER_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Bstr)
            if ([string]::IsNullOrWhiteSpace($env:OPENROUTER_API_KEY)) { throw 'STOP_EMPTY_KEY' }
            & $Python @ArgsBase dispatch
            $DispatchExit = $LASTEXITCODE
        } finally {
            Remove-Item Env:\OPENROUTER_API_KEY -ErrorAction SilentlyContinue
            if ($Bstr -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Bstr) }
            $Secure.Dispose()
            Write-Host 'OPENROUTER_KEY_REMOVED_FROM_PROCESS_ENV=YES' -ForegroundColor Green
        }
        if ($DispatchExit -ne 0 -and -not (Test-Path -LiteralPath $Lock)) { throw 'STOP_DISPATCH_PREFLIGHT' }
    } else { Write-Host 'PRIOR_ATTEMPT_LOCK_PRESENT — OFFLINE RESUME ONLY' -ForegroundColor Yellow }
    & $Python @ArgsBase finish
    if ($LASTEXITCODE -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT_NO_AUTOMATIC_REPOST' }
}
