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
    $Python='D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
    $Overlay='D:\WP2\kits\T11_DJ13658_LAST_VECTOR_MEMORY_RECOVERY_V5_20261124\dependency_overlay'
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'STOP_V4_VENV_MISSING' }
    if (-not (Test-Path -LiteralPath $Overlay -PathType Container)) { throw 'STOP_V5_DEPENDENCY_OVERLAY_MISSING' }
    $OldPath=$env:PYTHONPATH
    Remove-Item Env:\OPENROUTER_API_KEY -ErrorAction SilentlyContinue
    try {
        $env:PYTHONPATH=$Overlay
        & $Python -B (Join-Path $Kit 'test_v6.py')
        if ($LASTEXITCODE -ne 0) { throw 'STOP_OFFLINE_TESTS' }
        $Common=@('--repo','D:\WP2\runs\T11_DJ13658_SOURCE_PARENT_V1_20261123','--src','D:\WP2\active\d7-r4-integration\src','--root','D:\WP2\audit_results','--download',(Join-Path $HOME 'Downloads'))
        $Main=Join-Path $Kit 'run_v6.py'
        $Out='D:\WP2\audit_results\T11_DJ13658_SIP_RMCSS_V6_20261124'
        Write-Host '=== OFFLINE PREPARATION: V5 REUSE / FROZEN SIP / RMCSS ===' -ForegroundColor Cyan
        & $Python -B $Main @Common --mode preflight
        if ($LASTEXITCODE -ne 0) { throw 'STOP_PREFLIGHT_ZERO_NEW_POSTS' }
        if (Test-Path -LiteralPath (Join-Path $Out 'ATTEMPT_STARTED.json')) {
            Write-Host 'Existing attempt found. Offline evaluation only. No repost.' -ForegroundColor Yellow
            & $Python -B $Main @Common --mode finalize
            if ($LASTEXITCODE -ne 0) { throw 'STOP_REVIEW_EXISTING_ATTEMPT_NO_REPOST' }
            return
        }
        if (-not $Execute) { Write-Host 'PREFLIGHT_ONLY: no model POST.' -ForegroundColor Green; return }
        Write-Host 'GRAPH OFF: documented original recipe; distinct from graph-on R039 development pilot.' -ForegroundColor Yellow
        Write-Host 'DEVELOPMENT TRANSFER ONLY. NO CONFIRMATORY OR E2E CLAIM.' -ForegroundColor Yellow
        Write-Host 'OPENROUTER API KEY REQUIRED: one SIP POST only; zero embedding POSTs; no retry.' -ForegroundColor Yellow
        $Phrase='AUTHORIZE_V6_ONE_SIP_GRAPH_OFF_POST'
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
        Write-Host '=== OFFLINE SIP VALIDATION / COCHANGE SPARSE / FROZEN RMCSS ===' -ForegroundColor Cyan
        & $Python -B $Main @Common --mode finalize
        $OfflineExit=$LASTEXITCODE
        if ($PaidExit -ne 0 -or $OfflineExit -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT_NO_AUTOMATIC_REPOST' }
        Write-Host 'SIP_AND_RMCSS_COMPLETE_DEVELOPMENT' -ForegroundColor Green
    } finally {
        Remove-Item Env:\OPENROUTER_API_KEY -ErrorAction SilentlyContinue
        $env:PYTHONPATH=$OldPath
    }
}
