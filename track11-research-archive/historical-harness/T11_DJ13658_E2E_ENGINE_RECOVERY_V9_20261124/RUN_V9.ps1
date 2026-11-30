param([switch]$PullPinned,[switch]$StartDesktop)
& {
    $ErrorActionPreference='Stop'
    $PSNativeCommandUseErrorActionPreference=$false
    Set-StrictMode -Version Latest
    $Kit=$PSScriptRoot
    foreach ($Line in Get-Content -LiteralPath (Join-Path $Kit 'SHA256SUMS.txt')) {
        if ($Line -notmatch '^([a-f0-9]{64})  ([a-zA-Z0-9_.-]+)$') { throw 'STOP_MANIFEST_FORMAT' }
        $Expected=$Matches[1]; $File=Join-Path $Kit $Matches[2]
        if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) { throw 'STOP_KIT_DRIFT' }
    }
    $Python='D:\WP2\kits\T11_DJ13658_DENSE_MEMORY_FINISH_V4_20261124\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'STOP_PYTHON_MISSING' }
    Remove-Item Env:\OPENROUTER_API_KEY -ErrorAction SilentlyContinue
    & $Python -B (Join-Path $Kit 'test_recover.py')
    if ($LASTEXITCODE -ne 0) { throw 'STOP_OFFLINE_TESTS' }
    $ArgsV8=@('--wp2','D:\WP2','--download',(Join-Path $HOME 'Downloads'))
    if ($PullPinned) { $ArgsV8 += '--pull-pinned' }
    if ($StartDesktop) { $ArgsV8 += '--start-desktop' }
    & $Python -B (Join-Path $Kit 'recover.py') @ArgsV8
    if ($LASTEXITCODE -ne 0) { throw 'STOP_REVIEW_SAFE_RESULT' }
}
