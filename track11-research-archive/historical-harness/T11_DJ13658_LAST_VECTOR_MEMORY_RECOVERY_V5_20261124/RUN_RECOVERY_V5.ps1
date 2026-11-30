param([switch]$Execute)
& {
    $ErrorActionPreference='Stop'
    $PSNativeCommandUseErrorActionPreference=$false
    Set-StrictMode -Version Latest
    $Kit=$PSScriptRoot
    foreach ($Line in Get-Content -LiteralPath (Join-Path $Kit 'SHA256SUMS.txt')) {
        if ($Line -notmatch '^([0-9a-f]{64})  ([a-zA-Z0-9_.-]+)$') { throw 'STOP_MANIFEST_FORMAT' }
        $Expected=$Matches[1]; $File=Join-Path $Kit $Matches[2]
        if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) { throw 'STOP_KIT_CONTENT_DRIFT' }
    }
    Remove-Item Env:\OPENROUTER_API_KEY -ErrorAction SilentlyContinue
    $Python='D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'STOP_EXISTING_V4_VENV_MISSING' }
    $OldPythonPath=$env:PYTHONPATH
    $OldTried=$env:T11_V5_PYDANTIC_TRIED
    $env:PYTHONPATH=$null
    $env:T11_V5_PYDANTIC_TRIED=$null
    try {
        foreach ($Test in @('test_consolidated.py','test_resume.py','test_finish.py','test_recovery_v5.py')) {
            & $Python -B (Join-Path $Kit $Test)
            if ($LASTEXITCODE -ne 0) { throw 'STOP_OFFLINE_TEST_NO_POST' }
        }
        $Common=@('--repo','D:\WP2\runs\T11_DJ13658_SOURCE_PARENT_V1_20261123','--original-src','D:\WP2\active\d7-r4-integration\src','--root','D:\WP2\audit_results','--download',(Join-Path $HOME 'Downloads'))
        $Main=Join-Path $Kit 'recover_v5.py'
        Write-Host '=== OFFLINE SOURCE / MEMORY DIAGNOSTICS ===' -ForegroundColor Cyan
        & $Python -B $Main @Common --mode preflight
        $Pre=$LASTEXITCODE
        if ($Pre -eq 11) {
            Write-Host 'Confirmed missing Pydantic dependency; installing into isolated V5 target only (no model POST).' -ForegroundColor Yellow
            $Target=Join-Path $Kit 'dependency_overlay'
            & $Python -m pip --disable-pip-version-check install --only-binary=:all: --target $Target 'pydantic==2.12.5'
            if ($LASTEXITCODE -eq 0) { $env:PYTHONPATH=$Target }
            else { Write-Host 'Dependency install did not complete; retaining diagnostic evidence.' -ForegroundColor Yellow }
            $env:T11_V5_PYDANTIC_TRIED='1'
            & $Python -B $Main @Common --mode preflight
            $Pre=$LASTEXITCODE
        }
        if ($Pre -eq 0) { Write-Host 'V5 COMPLETE; no new POST required.' -ForegroundColor Green; return }
        if ($Pre -ne 10) { throw 'STOP_REVIEW_PREFLIGHT_NO_POST' }
        if (-not $Execute) { Write-Host 'Preflight only; no model POST.' -ForegroundColor Green; return }
        Write-Host "`nWARNING: OPENROUTER API KEY REQUIRED" -ForegroundColor Yellow
        Write-Host 'Exactly one new attempt is permitted: LONG_B132_I08424_R2. No retry or fallback.' -ForegroundColor Yellow
        $Phrase='AUTHORIZE_V5_ONE_LAST_VECTOR_POST'
        if ((Read-Host "Type $Phrase or ENTER to cancel") -cne $Phrase) { throw 'STOP_NOT_AUTHORIZED' }
        $Secure=$null; $Plain=$null; $PaidExit=99
        try {
            $Secure=Read-Host 'Enter OpenRouter API Key (hidden)' -AsSecureString
            $Plain=ConvertFrom-SecureString -SecureString $Secure -AsPlainText
            if ([string]::IsNullOrWhiteSpace($Plain)) { throw 'STOP_EMPTY_KEY' }
            $env:OPENROUTER_API_KEY=$Plain; $Plain=$null
            & $Python -B $Main @Common --mode paid --authorized $Phrase
            $PaidExit=$LASTEXITCODE
        } finally {
            Remove-Item Env:\OPENROUTER_API_KEY -ErrorAction SilentlyContinue
            $Plain=$null
            if ($null -ne $Secure) { $Secure.Dispose() }
            Write-Host 'OPENROUTER_KEY_REMOVED_FROM_PROCESS_ENV=YES' -ForegroundColor Green
        }
        Write-Host '=== OFFLINE DENSE / MEMORY / COCHANGE + SAFE HANDOFF ===' -ForegroundColor Cyan
        & $Python -B $Main @Common --mode offline
        $OfflineExit=$LASTEXITCODE
        if ($PaidExit -ne 0 -or $OfflineExit -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT_NO_AUTOMATIC_REPOST' }
        Write-Host 'DENSE_AND_MEMORY_COMPLETE' -ForegroundColor Green
    } finally {
        Remove-Item Env:\OPENROUTER_API_KEY -ErrorAction SilentlyContinue
        $env:PYTHONPATH=$OldPythonPath
        $env:T11_V5_PYDANTIC_TRIED=$OldTried
    }
}
