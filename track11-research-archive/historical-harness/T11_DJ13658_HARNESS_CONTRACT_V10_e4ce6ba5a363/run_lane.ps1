# run_lane.ps1 - EXTERNAL_FEASIBILITY lane on SWE-bench Verified (PowerShell 7, Docker Desktop / WSL2).
#
# Stages (run in order):
#   -Stage prepare    (no model cost)  : pick tasks by fixed seed, clone repos at base commit,
#                                        write GENERATOR INPUTS under <Work>\tasks and EVALUATOR-ONLY
#                                        material (gold patch, hidden eval.sh, FAIL_TO_PASS) under a
#                                        SEPARATE private root <Priv>\evalonly that is NEVER mounted
#                                        into any model-facing container. Also dry-runs the 20 requests.
#   -Stage generate   (20 model POSTs)  : asks for typed approval. The generate container mounts ONLY
#                                        <Work> (generator inputs + repos); <Priv> (gold) is absent.
#                                        The request-hash check is a HARD STOP on mismatch.
#   -Stage evaluate   (no model cost)   : pulls official per-instance images, runs tests with
#                                        --network none; restricted mounts (patch + eval.sh only).
#
# Isolation guarantees (per-lane): no host project Python runs on Windows; the only mounts into the
# generate container are the lane's own input tree, the shared repo volume, and the lane scripts RO;
# no Docker socket is mounted; evaluate runs --network none and mounts only the patch and eval.sh.
param(
  [Parameter(Mandatory)][ValidateSet('prepare','generate','evaluate')][string]$Stage,
  [string]$Work = 'D:\WP2\swe_lane_work',
  [string]$Priv = 'D:\WP2\swe_lane_work_private',
  [string]$EvalNetwork = 'none',
  [int]$EvalTimeoutSec = 1800,
  [string]$OnlyTask = ''
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false

if ($EvalNetwork -notin @('none', 'bridge')) { throw "STOP: EvalNetwork must be 'none' or 'bridge', got '$EvalNetwork'" }

$H = $PSScriptRoot
$Img = 'swelane:1'
$Vol = 'swelane_repos'
$LaneImageIdPath = Join-Path $Work 'LANE_IMAGE_ID.txt'
$ExpectedHashesSha = '0fb6780545cf5ecefd38d86cc8f74f20cc989822788f0162d9f4f4c6120728cf'

function Step($m) { Write-Host "[$Stage] $m" -ForegroundColor Cyan }
function Ok($m)   { Write-Host "  $m" -ForegroundColor Green }
function Bad($m)  { Write-Host "  $m" -ForegroundColor Red }

docker version --format '{{.Server.Version}}' | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'STOP: Docker is not running' }
New-Item -ItemType Directory -Force -Path $Work | Out-Null
New-Item -ItemType Directory -Force -Path $Priv | Out-Null

# Lane containers run as the unprivileged 'lane' user (built into the image). They mount ONLY the
# lane workspace: the script dir read-only, the repo volume, <Work>, and (for prepare/grade) <Priv>.
$CWithPriv = @('--rm', '--memory', '6g', '--cpus', '4', '--pids-limit', '512',
               '-v', "${H}:/h:ro", '-v', "${Vol}:/work/repos", '-v', "${Work}:/work", '-v', "${Priv}:/priv")
$CNoPriv   = @('--rm', '--memory', '6g', '--cpus', '4', '--pids-limit', '512',
               '-v', "${H}:/h:ro", '-v', "${Vol}:/work/repos", '-v', "${Work}:/work")

if ($Stage -eq 'prepare') {
  Step 'Building lane image (pinned base + deps, one time) ...'
  docker build -t $Img $H | Out-Host
  if ($LASTEXITCODE -ne 0) { throw 'STOP: image build failed' }
  $laneId = (docker image inspect $Img --format '{{.Id}}' | Out-String).Trim()
  if (Test-Path $LaneImageIdPath) {
    $prev = (Get-Content $LaneImageIdPath -Raw).Trim()
    if ($prev -ne $laneId) { throw "STOP: lane image identity changed ($prev -> $laneId); rebuild is not silent" }
  } else {
    Set-Content $LaneImageIdPath $laneId
  }
  Ok "Lane image id: $laneId"
  docker volume create $Vol | Out-Null
  # Repos volume is created root-owned; make it writable by the unprivileged 'lane' user (uid/gid 1000).
  docker run --rm -u 0:0 -v ${Vol}:/repos alpine:latest chown -R 1000:1000 /repos
  if ($LASTEXITCODE -ne 0) { throw 'STOP: could not chown repos volume for the lane user' }
  Step 'Selecting 10 tasks (seed 20261114) and cloning repos ...'
  docker run @CWithPriv $Img python /h/lane.py prepare --work /work --priv /priv | Out-Host
  if ($LASTEXITCODE -ne 0) { throw 'STOP: prepare failed' }
  Step 'Dry run: building and hashing all 20 requests (no model call) ...'
  docker run @CNoPriv $Img python /h/lane.py generate --work /work --extra-body-json /h/provider.json --dry-run | Out-Host
  if ($LASTEXITCODE -ne 0) { throw 'STOP: dry-run failed (fix schema divergences before generating)' }
  $got = (Get-FileHash (Join-Path $Work 'REQUEST_HASHES.json') -Algorithm SHA256).Hash.ToLower()
  Write-Host "  REQUEST_HASHES_SHA256 = $got"
  if ($got -eq $ExpectedHashesSha) { Ok 'REPRODUCIBLE: identical to the requests built in the reference test run' }
  else { Bad 'Differs from the reference test run - send me this output before generating; do NOT reuse an old REQUEST_HASHES.json' }
  Ok 'PREPARE DONE. Next: -Stage generate (needs $env:OPENROUTER_API_KEY).'
}

if ($Stage -eq 'generate') {
  if (-not $env:OPENROUTER_API_KEY) { throw 'STOP: set $env:OPENROUTER_API_KEY first' }
  $hf = Join-Path $Work 'REQUEST_HASHES.json'
  if (-not (Test-Path $hf)) { throw 'STOP: run -Stage prepare first' }
  $got = (Get-FileHash $hf -Algorithm SHA256).Hash.ToLower()
  Write-Host ''
  Write-Host "  About to send 20 POSTs (10 tasks x 2 arms), one attempt each, no retries." -ForegroundColor Yellow
  Write-Host "  Request set SHA256: $got" -ForegroundColor Yellow
  Write-Host "  Request-hash enforcement is a HARD STOP: any mismatch aborts the batch before the next POST." -ForegroundColor Yellow
  Write-Host "  Estimated cost: about USD 0.30 (no provider-side cap)." -ForegroundColor Yellow
  $ans = Read-Host 'Type APPROVE to send'
  if ($ans -cne 'APPROVE') { throw 'STOP: not approved, nothing sent' }
  [ordered]@{ approved_utc = (Get-Date).ToUniversalTime().ToString('o'); request_hashes_sha256 = $got;
              posts = 20; retries = 0; label = 'EXTERNAL_FEASIBILITY' } |
    ConvertTo-Json | Set-Content (Join-Path $Work 'APPROVAL.json') -Encoding utf8
  Step 'Generating (each request must match its approved hash; mismatch = batch STOP) ...'
  docker run @CNoPriv -e OPENROUTER_API_KEY $Img python /h/lane.py generate --work /work --extra-body-json /h/provider.json | Out-Host
  if ($LASTEXITCODE -ne 0) { throw 'STOP: generate aborted (HARD_STOP or failure); attempts already sent are preserved and counted' }
  Ok 'GENERATE DONE. Next: -Stage evaluate.'
}

if ($Stage -eq 'evaluate') {
  if (-not (Test-Path (Join-Path $Priv 'evalonly'))) { throw "STOP: <Priv>\evalonly not found. Run -Stage prepare first." }
  $man = Get-Content (Join-Path $Work 'LANE_MANIFEST.json') -Raw | ConvertFrom-Json
  $pr = Get-PSDrive ($Work.Substring(0,1)); $free = $pr.Free / 1GB
  Write-Host ("  Free space on work drive: {0:N0} GB (Docker images live on the Docker Desktop disk; allow ~40 GB)" -f $free)
  # Image-identity pinning: once a digest is recorded for a task image, a re-run must get the same digest.
  $rcptPath = Join-Path $Work 'EVAL_IMAGES_RECEIPT.json'
  $known = @{}
  if (Test-Path $rcptPath) {
    (Get-Content $rcptPath | ConvertFrom-Json) | ForEach-Object { $known[$_.instance_id] = $_.digest }
  }
  $receipt = @()
  $n = 0
  foreach ($t in $man.tasks) {
    $n++
    $iid = $t.instance_id
    if ($OnlyTask -and $iid -ne $OnlyTask) {
      Write-Host "($n/$($man.tasks.Count)) $iid : skipped (smoke gate -OnlyTask $OnlyTask)"; continue
    }
    if ($known.ContainsKey($iid)) { Step "($n/$($man.tasks.Count)) $iid : pinned digest present for image $($t.image)" }
    else { Step "($n/$($man.tasks.Count)) $iid : pulling $($t.image)" }
    docker pull $t.image | Out-Null
    if ($LASTEXITCODE -ne 0) { Bad 'pull failed - task marked ENV_ERROR'; continue }
    $digest = (docker image inspect $t.image --format '{{index .RepoDigests 0}}' | Out-String).Trim()
    if ($known.ContainsKey($iid) -and $known[$iid] -ne $digest) {
      throw "STOP: image identity changed for $iid ($($known[$iid]) -> $digest); refusing to evaluate on an unpinned image"
    }
    $evalDir = Join-Path $Priv "evalonly\$iid"
    $modes = [ordered]@{
      'PARENT' = Join-Path $evalDir 'empty.diff'
      'GOLD'   = Join-Path $evalDir 'gold.diff'
      'C-BM25' = Join-Path $Work "patches\C-BM25\$iid.diff"
      'C-GOLD' = Join-Path $Work "patches\C-GOLD\$iid.diff"
    }
    foreach ($m in $modes.Keys) {
      $patch = $modes[$m]
      if ($m -like 'C-*' -and (-not (Test-Path $patch) -or (Get-Item $patch).Length -eq 0)) {
        Write-Host "    $m : no patch (format failure counted in grading)"; continue
      }
      $logDir = Join-Path $Work "logs\$m"; New-Item -ItemType Directory -Force -Path $logDir | Out-Null
      $log = Join-Path $logDir "$iid.log"
      if (Test-Path $log) { Write-Host "    $m : log exists, kept (no re-run)"; continue }
      # Restricted mounts: evaluation container sees ONLY the chosen patch and the official eval.sh.
      # --network none. Output markers match swebench.harness.constants exactly (parity with the
      # official log parsers); a wall-clock timeout is recorded as '>>>>> Tests Timed Out'.
      $inner = "cd /testbed; if [ -s /tmp/patch.diff ]; then git apply -v /tmp/patch.diff >/dev/null 2>&1 || { echo '>>>>> Patch Apply Failed'; exit 0; }; fi; timeout $EvalTimeoutSec bash /eval/eval.sh; rc=`$?; if [ `$rc -eq 124 ]; then echo '>>>>> Tests Timed Out'; elif [ `$rc -ne 0 ]; then echo '>>>>> Tests Errored'; fi"
      $RunArgs = @('run', '--rm', '--network', $EvalNetwork, '--memory', '8g', '--cpus', '4', '--pids-limit', '2048',
                   '-v', "${patch}:/tmp/patch.diff:ro",
                   '-v', "$(Join-Path $evalDir 'eval.sh'):/eval/eval.sh:ro",
                   $t.image, '/bin/bash', '-c', $inner)
      & docker @RunArgs 2>&1 | Out-File -LiteralPath $log -Encoding utf8
      Write-Host "    $m : done -> logs\$m\$iid.log"
    }
    $receipt += [ordered]@{ instance_id = $iid; image = $t.image; digest = $digest; network = $EvalNetwork }
    $receipt | ConvertTo-Json | Set-Content $rcptPath -Encoding utf8
  }
  # Grading is fully offline: lane.py builds the official test spec from the already-saved
  # evaluator-only rows, so NO GitHub requirements fetch is needed. Grade runs --network none like
  # the evaluated containers, keeping the whole test-execution environment isolated. Any grader
  # exception produces a nonzero stage exit (lane.py raises / returns 1) and this STOPs the stage.
  Step 'Grading with official SWE-bench log parsers (offline, --network none) ...'
  docker run @CWithPriv --network none $Img python /h/lane.py grade --work /work --priv /priv
  if ($LASTEXITCODE -ne 0) { throw "STOP: grade failed (exit $LASTEXITCODE); inspect RESULTS logs before trusting any verdict" }
  Ok "Results: $Work\RESULTS.md and RESULTS.csv"
}