#!/usr/bin/env python3
"""
lane_resume.py - resumable generate-stage runner for the EXTERNAL_FEASIBILITY lane.

Separately versioned minimal runner (TRACK 1.1). It does NOT modify
lane.py / generate.py / run_lane.ps1. Protocol identical to lane.py generate:
  model qwen/qwen3-coder, base https://openrouter.ai/api/v1, extra body
  {provider:{order:["deepinfra/turbo"],allow_fallbacks:false}},
  temperature=0, max_output_tokens=16384, one POST per remaining attempt,
  no retries, no fallback providers, no manually corrected responses.

Safety corrections (final batch):
  1. CEILING before EVERY POST: recorded actual spending (validated numeric for
     every completed attempt; STOP on missing/invalid cost data) plus a
     conservative upper bound for the next request
     (prompt_chars/4.7 * 0.30e-6 + max_output_tokens * 1.0e-6 USD) must stay
     <= --ceiling. The approval file's ceiling must equal the runtime ceiling.
     A large provider account balance is NOT treated as an enforced limit.
  2. POST_STARTED receipt (fsync-durable) is written to runs/receipts/ BEFORE
     each request. After interruption, any attempt that has a POST_STARTED
     receipt but is not a complete+verified attempt, or any existing attempt
     directory that is not complete+verified, STOPS for reconciliation and is
     never automatically retried. Absence of raw_response.json is never assumed
     to prove no paid request occurred.
  3. Generation completion is followed by the existing E2E evaluation stage
     (resume_generate.ps1 chains run_lane.ps1 -Stage evaluate); this script
     only runs generation (model POSTs) and regenerates the derived
     predictions_<arm>.jsonl / SPEND_LEDGER.csv deterministically.

Skip rule (unchanged semantics): an attempt is SKIPPED only when all of
  request.json + attempt.json + manifest.sha256.json exist, every
  manifest-listed file hash matches actual bytes, attempt.request_sha256 equals
  the value frozen in REQUEST_HASHES.json, and the attempt is a live MODEL
  result. Never overwritten, never repeated.
"""
import argparse, csv, hashlib, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ARMS = ("C-BM25", "C-GOLD")
FROZEN_REQUEST_SET_SHA256 = "0fb6780545cf5ecefd38d86cc8f74f20cc989822788f0162d9f4f4c6120728cf"
MODEL = "qwen/qwen3-coder"
BASE_URL = "https://openrouter.ai/api/v1"
MAX_OUTPUT_TOKENS = 16384
MAX_PROMPT_CHARS = 800000
# observed DeepInfra rates for qwen3-coder on OpenRouter (verified 2026-11-14)
RATE_PROMPT_PER_TOKEN = 0.30e-6
RATE_COMPLETION_PER_TOKEN = 1.0e-6
CHARS_PER_TOKEN_EST = 4.7  # conservative (observed 4.66-5.02)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p):
    return sha(open(p, "rb").read())


def fail(msg):
    print("STOP: %s" % msg)
    sys.exit(1)


class Attempt(object):
    def __init__(self, iid, arm, key):
        self.iid, self.arm, self.key = iid, arm, key
        self.out = os.path.join("runs", "live", arm, iid)
        self.receipt = os.path.join("runs", "receipts", "%s__%s_POST_STARTED.json" % (iid, arm))
        self.dry = os.path.join("runs", "dry", arm, iid)
        self.prompt_chars = None
        self.plan = None  # PRESERVED | TO_RUN | RECONCILE | BILLING_AMBIGUOUS
        self.reason = ""
        self.actual_cost = None
        self.ub = None


def verify_attempt(work, at, frozen):
    """Return (plan, reason, cost_or_None). plan PRESERVED/RECONCILE."""
    out = os.path.join(work, at.out)
    need = ("attempt.json", "request.json", "manifest.sha256.json")
    if not all(os.path.exists(os.path.join(out, n)) for n in need):
        return ("RECONCILE",
                "existing non-verified attempt dir; never auto-reset (absence of raw_response.json "
                "does not prove no paid request occurred)", None)
    try:
        attj = json.load(open(os.path.join(out, "attempt.json")))
        manj = json.load(open(os.path.join(out, "manifest.sha256.json")))
    except Exception as e:
        return ("RECONCILE", "unparseable preserved json: %r" % (e,), None)
    if attj.get("source") != "MODEL" or attj.get("status") in (None, "", "DRY_RUN_NO_CALL"):
        return ("RECONCILE", "status/source %r/%r not a live MODEL attempt" % (attj.get("status"), attj.get("source")), None)
    if attj.get("request_sha256") != frozen.get(at.key):
        return ("RECONCILE", "request_sha256 %s != frozen %s"
                % (attj.get("request_sha256"), frozen.get(at.key)), None)
    bad, missing = [], []
    for name, exp in manj.items():
        p = os.path.join(out, name)
        if not os.path.exists(p):
            missing.append(name)
        elif sha_file(p) != exp:
            bad.append(name)
    if bad or missing:
        return ("RECONCILE", "preserved file hashes differ (bad=%s missing=%s)" % (bad, missing), None)
    u = attj.get("usage") or {}
    cost = u.get("cost")
    if cost is None or str(cost).strip() in ("", "None"):
        return ("RECONCILE", "missing/invalid cost data in preserved attempt (cannot enforce ceiling)", None)
    try:
        cost = float(cost)
    except (TypeError, ValueError):
        return ("RECONCILE", "non-numeric cost %r (cannot enforce ceiling)" % (cost,), None)
    return ("PRESERVED", "complete & verified: status=%s cost=%.7f" % (attj.get("status"), cost), cost)


def upper_bound(at, max_output_tokens):
    """Conservative USD bound for one request: prompt chars -> tokens + max completion."""
    if at.prompt_chars is None:
        pchars = MAX_PROMPT_CHARS  # fail-safe conservatism (all 18 have dry-run chars)
    else:
        pchars = at.prompt_chars
    return pchars / CHARS_PER_TOKEN_EST * RATE_PROMPT_PER_TOKEN + max_output_tokens * RATE_COMPLETION_PER_TOKEN


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cmd", choices=("resume",), nargs="?")
    ap.add_argument("--work", required=True)
    ap.add_argument("--extra-body-json")
    ap.add_argument("--ceiling", type=float, default=1.00)
    ap.add_argument("--approval", default=None)
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--base-url", default=BASE_URL)
    ap.add_argument("--max-output-tokens", type=int, default=MAX_OUTPUT_TOKENS)
    ap.add_argument("--max-prompt-chars", type=int, default=MAX_PROMPT_CHARS)
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    os.chdir(work)

    # 1. frozen request-hash set identity (HARD STOP on mismatch)
    hashes_path = os.path.join(work, "REQUEST_HASHES.json")
    got = sha_file(hashes_path)
    if got != FROZEN_REQUEST_SET_SHA256:
        fail("REQUEST_HASHES.json SHA256=%s != frozen %s; refusing any POST" % (got, FROZEN_REQUEST_SET_SHA256))
    frozen = json.load(open(hashes_path))
    if len(frozen) != 20:
        fail("REQUEST_HASHES.json has %d entries, expected 20" % len(frozen))

    man = json.load(open(os.path.join(work, "LANE_MANIFEST.json")))
    if len(man["tasks"]) != 10:
        fail("LANE_MANIFEST.json has %d tasks, expected 10" % len(man["tasks"]))

    attempts = []
    for t in man["tasks"]:
        for arm in ARMS:
            at = Attempt(t["instance_id"], arm, "%s|%s" % (t["instance_id"], arm))
            dry = os.path.join(work, at.dry, "attempt.json")
            if os.path.exists(dry):
                at.prompt_chars = json.load(open(dry)).get("prompt_chars")
            attempts.append(at)

    # 2. classify (no auto-reset of ANY existing state; receipts make billing explicit)
    for at in attempts:
        receipt_present = os.path.exists(os.path.join(work, at.receipt))
        if os.path.isdir(os.path.join(work, at.out)):
            plan, reason, cost = verify_attempt(work, at, frozen)
            if plan == "RECONCILE":
                at.plan, at.reason = "RECONCILE", reason
                continue
            at.plan, at.reason = plan, reason
            at.actual_cost = cost
            continue
        if receipt_present:
            at.plan, at.reason = "BILLING_AMBIGUOUS", \
                "POST_STARTED receipt exists but attempt incomplete; STOP for reconciliation, never auto-retry"
            continue
        at.plan, at.reason = "TO_RUN", "no output directory (dry hash present)" if at.prompt_chars else \
            "no output directory and no dry-run prompt_chars (conservative bound used)"

    # 3. plan + ceiling report
    for at in attempts:
        if at.plan == "RECONCILE":
            fail("reconciliation required: %s (%s); nothing sent" % (at.key, at.reason))
        if at.plan == "BILLING_AMBIGUOUS":
            fail("ambiguous billing: %s (%s); nothing sent, do NOT auto-retry" % (at.key, at.reason))
    spent = sum(at.actual_cost for at in attempts if at.plan == "PRESERVED")
    pending = [at for at in attempts if at.plan == "TO_RUN"]
    for at in pending:
        at.ub = upper_bound(at, a.max_output_tokens)
    total_est = spent + sum(at.ub for at in pending)
    print("RESUME PLAN (frozen task order):")
    for at in attempts:
        extra = " ub=%.5f" % at.ub if at.plan == "TO_RUN" else ""
        print("  %-10s %-42s %s%s" % (at.plan, at.key, at.reason, extra))
    print("  PRESERVED=%d  TO_RUN=%d" % (sum(1 for at in attempts if at.plan == "PRESERVED"), len(pending)))
    print("  spent_recorded=%.6f USD  conservative_additional=%.6f USD  total_upper=%.6f USD  ceiling=%.2f USD"
          % (spent, total_est - spent, total_est, a.ceiling))
    if total_est > a.ceiling:
        fail("total upper bound %.4f USD exceeds ceiling %.2f USD; no POST sent" % (total_est, a.ceiling))
    if a.plan_only:
        print("PLAN_ONLY: no model POST made.")
        return 0

    # 4. approval gate: typed APPROVE_18 artifact; ceiling must match runtime ceiling
    app_path = a.approval or os.path.join(work, "APPROVAL_RESUME.json")
    if not os.path.exists(app_path):
        fail("no approval file %s; run resume_generate.ps1 and type APPROVE_18 (no POST sent)" % app_path)
    appr = json.load(open(app_path))
    if appr.get("approved_phrase") != "APPROVE_18":
        fail("approval file does not contain approved_phrase=APPROVE_18")
    if appr.get("request_hashes_sha256") != FROZEN_REQUEST_SET_SHA256:
        fail("approval binds a different REQUEST_HASHES SHA256; refusing")
    if int(appr.get("posts", -1)) < len(pending):
        fail("approval allows %s POSTs but %d remain; re-approve" % (appr.get("posts"), len(pending)))
    try:
        appr_ceiling = float(appr.get("ceiling"))
    except (TypeError, ValueError):
        fail("approval file has invalid ceiling %r" % (appr.get("ceiling"),))
    if abs(appr_ceiling - a.ceiling) > 1e-9:
        fail("approval ceiling %.2f != runtime ceiling %.2f; refusing" % (appr_ceiling, a.ceiling))
    print("APPROVAL_OK posts_granted=%s ceiling=%.2f (matches runtime)" % (appr.get("posts"), a.ceiling))

    # 5. run pending attempts: per-POST ceiling gate + POST_STARTED receipt
    hard_stop = None
    spent_now = spent
    n_posts = 0
    receipts_dir = os.path.join(work, "runs", "receipts")
    os.makedirs(receipts_dir, exist_ok=True)
    for at in attempts:
        if hard_stop:
            break
        if at.plan != "TO_RUN":
            continue
        # correction 1: ceiling gate BEFORE this POST (recorded actuals + upper bound of next request)
        if spent_now + at.ub > a.ceiling + 1e-12:
            hard_stop = ("ceiling guard: spent %.6f + next-request upper bound %.6f > ceiling %.2f; "
                         "no further POSTs" % (spent_now, at.ub, a.ceiling))
            break
        # correction 2: durable POST_STARTED receipt BEFORE the request
        receipt = {"iid": at.iid, "arm": at.arm, "request_sha256": frozen[at.key],
                   "model": a.model, "base_url": a.base_url,
                   "provider_policy": "deepinfra/turbo allow_fallbacks=false",
                   "max_output_tokens": a.max_output_tokens, "ceiling": a.ceiling,
                   "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "phase": "TRACK11_RESUME"}
        with open(os.path.join(work, at.receipt), "w", encoding="utf-8") as f:
            f.write(json.dumps(receipt, indent=2))
            f.flush()
            os.fsync(f.fileno())
        out = os.path.join(work, at.out)
        cmd = [sys.executable, os.path.join(HERE, "generate.py"),
               "--repo", os.path.join(work, "repos", at.iid),
               "--request", os.path.join(work, "tasks", at.iid, "request.txt"),
               "--scope", os.path.join(work, "tasks", at.iid, "scope_%s.txt" % at.arm),
               "--out", out, "--model", a.model, "--base-url", a.base_url,
               "--max-output-tokens", str(a.max_output_tokens),
               "--max-prompt-chars", str(a.max_prompt_chars),
               "--instance-id", at.iid]
        if a.extra_body_json:
            cmd += ["--extra-body-json", a.extra_body_json]
        cmd += ["--expect-request-sha256", frozen[at.key]]
        rc = subprocess.run(cmd).returncode
        n_posts += 1
        attj = json.load(open(os.path.join(out, "attempt.json")))
        status = attj.get("status")
        print("LIVE %-8s %-42s status=%-12s rc=%d" % (at.arm, at.iid, status, rc))
        # correction 1: every billed attempt must carry numeric cost data
        u = attj.get("usage") or {}
        cost = u.get("cost")
        if cost is None or str(cost).strip() in ("", "None"):
            hard_stop = "missing/invalid cost data after POST on %s (status %s); STOP for reconciliation" % (at.key, status)
            break
        try:
            cost = float(cost)
        except (TypeError, ValueError):
            hard_stop = "non-numeric cost %r after POST on %s; STOP for reconciliation" % (cost, at.key)
            break
        at.actual_cost = cost
        spent_now += cost
        if rc != 0:
            if status == "REQUEST_SHA_MISMATCH":
                hard_stop = "request-hash mismatch on %s (built %s != approved %s); no further POSTs" % (
                    at.key, attj.get("request_sha256"), frozen[at.key])
            elif status == "HTTP_ERROR" and str(attj.get("http_status", "")).startswith("4"):
                hard_stop = "HTTP 4xx (status %s) on %s; no further POSTs" % (attj.get("http_status"), at.key)

    # 6. regenerate derived artifacts deterministically from preserved live state
    #    (patches/<arm>/<iid>.diff mirrors lane.py generate exactly: empty file for
    #    non-PATCH_READY attempts, which run_lane.ps1 evaluate counts as FORMAT_FAIL)
    write_predictions(work)
    write_patches(work)
    write_ledger(work)
    print("RESUME_DONE posts_sent=%d spent_recorded_after=%.6f USD" % (n_posts, spent_now))
    if hard_stop:
        fail("HARD_STOP: %s" % hard_stop)
    return 0


def write_predictions(work):
    for arm in ARMS:
        rows = []
        base = os.path.join(work, "runs", "live", arm)
        if os.path.isdir(base):
            for iid in sorted(os.listdir(base)):
                attp = os.path.join(base, iid, "attempt.json")
                if not os.path.exists(attp):
                    continue
                attj = json.load(open(attp))
                patch = ""
                pd = os.path.join(base, iid, "patch.diff")
                if attj.get("status") == "PATCH_READY" and os.path.exists(pd):
                    patch = open(pd, encoding="utf-8").read()
                rows.append({"instance_id": iid,
                             "model_name_or_path": "%s|%s" % (MODEL, arm),
                             "model_patch": patch, "attempt_status": attj.get("status"),
                             "usage": attj.get("usage"), "prompt_chars": attj.get("prompt_chars")})
        with open(os.path.join(work, "predictions_%s.jsonl" % arm), "w", newline="\n") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        print("WROTE predictions_%s.jsonl (%d rows)" % (arm, len(rows)))


def write_patches(work):
    for arm in ARMS:
        base = os.path.join(work, "runs", "live", arm)
        dest = os.path.join(work, "patches", arm)
        os.makedirs(dest, exist_ok=True)
        if not os.path.isdir(base):
            continue
        for iid in sorted(os.listdir(base)):
            attp = os.path.join(base, iid, "attempt.json")
            if not os.path.exists(attp):
                continue
            attj = json.load(open(attp))
            patch = ""
            pd = os.path.join(base, iid, "patch.diff")
            if attj.get("status") == "PATCH_READY" and os.path.exists(pd):
                patch = open(pd, encoding="utf-8").read()
            open(os.path.join(dest, iid + ".diff"), "w", newline="\n").write(patch)
        print("WROTE patches/%s/*.diff (%d tasks)" % (arm, len(os.listdir(dest))))


def write_ledger(work):
    rows = []
    for arm in ARMS:
        base = os.path.join(work, "runs", "live", arm)
        if not os.path.isdir(base):
            continue
        for iid in sorted(os.listdir(base)):
            attp = os.path.join(base, iid, "attempt.json")
            if not os.path.exists(attp):
                continue
            attj = json.load(open(attp))
            u = attj.get("usage") or {}
            rows.append({"instance_id": iid, "arm": arm, "status": attj.get("status"),
                         "request_sha256": attj.get("request_sha256"),
                         "prompt_tokens": u.get("prompt_tokens", ""),
                         "completion_tokens": u.get("completion_tokens", ""),
                         "cost_usd": u.get("cost", ""),
                         "utc": attj.get("utc", "")})
    with open(os.path.join(work, "SPEND_LEDGER.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["instance_id", "arm", "status", "request_sha256",
                                          "prompt_tokens", "completion_tokens", "cost_usd", "utc"])
        w.writeheader()
        w.writerows(rows)
    total = sum(float(r["cost_usd"]) for r in rows if str(r["cost_usd"]) not in ("", "None"))
    print("WROTE SPEND_LEDGER.csv (%d billed attempts, total %.6f USD)" % (len(rows), total))


if __name__ == "__main__":
    sys.exit(main())