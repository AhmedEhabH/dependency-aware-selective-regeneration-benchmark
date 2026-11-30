# resume_generate.ps1 - TRACK 1.1 resumable generate stage (18 remaining original attempts).
# Runs the SAME protocol as run_lane.ps1 -Stage generate (one POST per remaining arm,
# no retries, provider deepinfra/turbo allow_fallbacks=false), but skips the two
# verified preserved attempts for django__django-11119 instead of aborting on them.
#
# Safety (final batch):
#   * USD 1.00 aggregate ceiling ENFORCED before every POST by lane_resume.py using
#     recorded actual spending + a conservative upper bound for the next request;
#     STOP on missing/invalid cost data. The approval file's ceiling must equal the
#     runtime ceiling. The provider ACCOUNT BALANCE is NOT an enforced USD 1 limit.
#   * A POST_STARTED receipt is durably written before each request; interrupted /
#     ambiguous attempts STOP for reconciliation and are never auto-retried.
#   * On generation completion, the existing E2E evaluation stage runs
#     (run_lane.ps1 -Stage evaluate, unmodified protocol).
#
# Requires:
#   $env:OPENROUTER_API_KEY (or -ApiKey) set
#   swelane:1 image id == LANE_IMAGE_ID.txt, swelane_repos volume at frozen commits,
#   REQUEST_HASHES.json SHA256 == the frozen value (hard stop otherwise).
param(
  [string]$Work = 'D:\WP2\swe_lane_work',
  [string]$ApiKey = $env:OPENROUTER_API_KEY,
  [switch]$PlanOnly
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false

$H = $PSScriptRoot
$Img = 'swelane:1'
$Vol = 'swelane_repos'
$ExpectedHashesSha = '0fb6780545cf5ecefd38d86cc8f74f20cc989822788f0162d9f4f4c6120728cf'
$Ceiling = 1.00

function Step($m) { Write-Host "[resume] $m" -ForegroundColor Cyan }
function Ok($m)   { Write-Host "  $m" -ForegroundColor Green }

docker version --format '{{.Server.Version}}' | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'STOP: Docker is not running' }
if (-not $ApiKey) { throw 'STOP: set $env:OPENROUTER_API_KEY (or pass -ApiKey) first' }

# lane image identity pin
$laneId = (docker image inspect $Img --format '{{.Id}}' | Out-String).Trim()
$recorded = (Get-Content (Join-Path $Work 'LANE_IMAGE_ID.txt') -Raw).Trim()
if ($laneId -ne $recorded) { throw "STOP: lane image identity changed ($recorded -> $laneId); do not rebuild silently" }
Ok "Lane image pinned: $laneId"

# frozen request-hash set
$hf = Join-Path $Work 'REQUEST_HASHES.json'
if (-not (Test-Path $hf)) { throw 'STOP: REQUEST_HASHES.json missing; run -Stage prepare first' }
$got = (Get-FileHash $hf -Algorithm SHA256).Hash.ToLower()
if ($got -ne $ExpectedHashesSha) { throw "STOP: REQUEST_HASHES SHA256=$got != frozen $ExpectedHashesSha" }
Ok "Frozen REQUEST_HASHES SHA256: $got"

$CNoPriv = @('--rm', '--memory', '6g', '--cpus', '4', '--pids-limit', '512',
             '-v', "${H}:/h:ro", '-v', "${Vol}:/work/repos", '-v', "${Work}:/work")

Step 'Plan check (verify preserved attempts + ceiling; NO model POST) ...'
docker run @CNoPriv $Img python /h/lane_resume.py resume --work /work --extra-body-json /h/provider.json --ceiling $Ceiling --plan-only
if ($LASTEXITCODE -ne 0) { throw 'STOP: plan check failed; fix before any POST' }

if ($PlanOnly) { Write-Host 'PLAN_ONLY: done, no POST sent.' -ForegroundColor Yellow; exit 0 }

Write-Host ''
Write-Host "  About to send 18 POSTs (9 remaining tasks x 2 arms, one attempt each, no retries)." -ForegroundColor Yellow
Write-Host "  Protocol frozen: qwen/qwen3-coder @ deepinfra/turbo, allow_fallbacks=false, temperature=0." -ForegroundColor Yellow
Write-Host "  Price (DeepInfra qwen3-coder, verified): USD 0.30/M prompt, 1.00/M completion tokens." -ForegroundColor Yellow
Write-Host "  ENFORCEMENT: runtime USD $Ceiling ceiling before EVERY POST (recorded actuals + next-request" -ForegroundColor Yellow
Write-Host "  upper bound), per-request SHA256 pinning, typed approval, 18-POST cap. The provider" -ForegroundColor Yellow
Write-Host "  account balance (~USD 30 available) is NOT an enforced USD 1 limit." -ForegroundColor Yellow
$ans = Read-Host 'Type APPROVE_18 to send'
if ($ans -cne 'APPROVE_18') { throw 'STOP: not approved, nothing sent' }
[ordered]@{ approved_phrase = 'APPROVE_18'; approved_utc = (Get-Date).ToUniversalTime().ToString('o');
            request_hashes_sha256 = $got; posts = 18; ceiling = $Ceiling;
            retries = 0; label = 'TRACK11_RESUME' } |
  ConvertTo-Json | Set-Content (Join-Path $Work 'APPROVAL_RESUME.json') -Encoding utf8
Ok "Wrote APPROVAL_RESUME.json"

Step 'Generating remaining attempts (checkpointed, one POST each, request-hash + ceiling enforced) ...'
docker run @CNoPriv -e OPENROUTER_API_KEY=$ApiKey $Img python /h/lane_resume.py resume --work /work --extra-body-json /h/provider.json --ceiling $Ceiling
if ($LASTEXITCODE -ne 0) { throw "STOP: resume aborted (HARD_STOP or failure). Completed attempts are preserved under runs/live/ and SPEND_LEDGER.csv; resumable command is the same invocation. Stopping BEFORE evaluation." }
Ok 'GENERATION COMPLETE'

Step 'E2E evaluation (existing protocol: run_lane.ps1 -Stage evaluate) ...'
& (Join-Path $H 'run_lane.ps1') -Stage evaluate -Work $Work
if ($LASTEXITCODE -ne 0) { throw 'STOP: evaluation stage failed; inspect logs before trusting any verdict' }
Ok "RESULTS: $Work\RESULTS.md and RESULTS.csv"