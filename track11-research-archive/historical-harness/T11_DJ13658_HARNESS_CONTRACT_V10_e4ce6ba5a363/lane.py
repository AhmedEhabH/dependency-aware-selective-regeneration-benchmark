#!/usr/bin/env python3
"""
lane.py - EXTERNAL_FEASIBILITY lane on SWE-bench Verified (selective regeneration).

Subcommands (each runs inside its own Python container; never on the Windows host):
  prepare   network ON,  no docker socket : pick tasks by fixed seed, clone repos at base
            commit, write request/scope files per arm, write eval scripts + image names.
  generate  network ON (model API only)  : call generate.py once per task x arm.
            --dry-run first -> REQUEST_HASHES.json; the real run refuses any request whose
            hash is not in that file.
  grade     network OFF                  : parse evaluator logs with the official
            SWE-bench parsers, write RESULTS.csv and RESULTS.md.
Evaluation itself (applying patches and running tests) is done by run_lane.ps1 with
`docker run --network none` on the official per-instance images. No docker socket mount.

Arms (fixed before any call):
  C-BM25 : editable scope = BM25 top-k non-test .py files of the repo at base commit.
  C-GOLD : editable scope = non-test files changed by the reference patch (diagnostic ceiling).
The generator sees only the problem statement and the scope files. Never hints, tests or patches.
"""
import argparse, csv, hashlib, json, os, random, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
DATASET = "princeton-nlp/SWE-bench_Verified"
ARMS = ("C-BM25", "C-GOLD")


def sh(args, cwd=None, check=True):
    p = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if check and p.returncode:
        raise SystemExit("FAILED: %s\n%s" % (" ".join(args), p.stdout.decode("utf-8", "replace")[-2000:]))
    return p.stdout.decode("utf-8", "replace")


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


def patch_files(patch):
    return sorted(set(re.findall(r"^diff --git a/(\S+) b/", patch, flags=re.M)))


def is_test_path(p):
    return bool(re.search(r"(^|/)(tests?|testing)/|(^|/)test_[^/]*\.py$|_tests?\.py$|(^|/)conftest\.py$", p))


def load():
    from datasets import load_dataset
    return [dict(r) for r in load_dataset(DATASET, split="test")]


def cmd_prepare(a):
    from swebench.harness.test_spec.test_spec import make_test_spec
    rows = load()
    ids = sorted(r["instance_id"] for r in rows)
    pick = random.Random(a.seed).sample(ids, a.n)
    by = {r["instance_id"]: r for r in rows}
    os.makedirs(a.work, exist_ok=True)
    manifest = {"dataset": DATASET, "dataset_size": len(rows), "seed": a.seed, "n": a.n,
                "bm25_k": a.k, "arms": list(ARMS), "selection_rule":
                "random.Random(seed).sample(sorted(instance_ids), n); no filtering",
                "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "tasks": []}
    # Physical custody: generator inputs (request, scopes) live under <work>/tasks.
    # Gold patches, hidden tests (eval.sh) and FAIL_TO_PASS/PASS_TO_PASS (EVAL_ROWS) live
    # under a SEPARATE <priv>/evalonly tree that is NEVER mounted into any model-facing
    # (generate) container. generate.py is also clawback-guarded below (HERE == lane dir).
    priv = getattr(a, "priv", None)
    if priv is None:
        raise SystemExit("STOP: prepare requires --priv (private evaluator-only root)")
    os.makedirs(priv, exist_ok=True)
    for iid in pick:
        r = by[iid]
        t = os.path.join(a.work, "tasks", iid)
        os.makedirs(t, exist_ok=True)
        eonly = os.path.join(priv, "evalonly", iid)
        os.makedirs(eonly, exist_ok=True)
        repo_dir = os.path.join(a.work, "repos", iid)
        if not os.path.isdir(os.path.join(repo_dir, ".git")):
            sh(["git", "clone", "-q", "--filter=blob:none", "--no-checkout",
                "https://github.com/%s.git" % r["repo"], repo_dir])
        sh(["git", "-c", "advice.detachedHead=false", "checkout", "-q", "--force", r["base_commit"]], cwd=repo_dir)
        head = sh(["git", "rev-parse", "HEAD"], cwd=repo_dir).strip()
        if head != r["base_commit"]:
            raise SystemExit("base commit mismatch for %s" % iid)
        open(os.path.join(t, "request.txt"), "w", encoding="utf-8").write(r["problem_statement"])
        gold_src = [p for p in patch_files(r["patch"]) if not is_test_path(p)]
        open(os.path.join(t, "scope_C-GOLD.txt"), "w").write("\n".join(gold_src) + "\n")
        sh([sys.executable, os.path.join(HERE, "select_bm25.py"), "--repo", repo_dir, "--request",
            os.path.join(t, "request.txt"), "--k", str(a.k), "--out", os.path.join(t, "scope_C-BM25.txt"),
            "--ranking-out", os.path.join(eonly, "bm25_ranking.json")])
        spec = make_test_spec(r, namespace="swebench")
        # evaluator-only material lives under <priv>/evalonly/<iid> (never mounted to generate)
        open(os.path.join(eonly, "eval.sh"), "w", newline="\n").write(spec.eval_script)
        open(os.path.join(eonly, "gold.diff"), "w", newline="\n").write(r["patch"])
        open(os.path.join(eonly, "empty.diff"), "w").write("")
        bm = [x.strip() for x in open(os.path.join(t, "scope_C-BM25.txt")) if x.strip() and not x.startswith("#")]
        rec = {"instance_id": iid, "repo": r["repo"], "base_commit": r["base_commit"],
               "image": spec.instance_image_key, "version": r["version"], "difficulty": r.get("difficulty"),
               "gold_source_files": gold_src, "bm25_scope": bm,
               "bm25_covers_all_gold": all(g in bm for g in gold_src),
               "n_f2p": len(json.loads(r["FAIL_TO_PASS"])), "n_p2p": len(json.loads(r["PASS_TO_PASS"])),
               "request_sha256": sha(r["problem_statement"])}
        manifest["tasks"].append(rec)
        print("PREPARED %-45s gold=%d bm25_covers_gold=%s image=%s" % (iid, len(gold_src), rec["bm25_covers_all_gold"], rec["image"]))
    json.dump(manifest, open(os.path.join(a.work, "LANE_MANIFEST.json"), "w"), indent=2)
    eval_rows = os.path.join(priv, "evalonly", "EVAL_ROWS.json")
    json.dump([by[i] for i in pick], open(eval_rows, "w"))  # evaluator-only, under private root
    with open(os.path.join(a.work, "IMAGES.txt"), "w", newline="\n") as f:
        for t in manifest["tasks"]:
            f.write(t["image"] + "\n")
    print("MANIFEST_SHA256=%s" % sha(open(os.path.join(a.work, "LANE_MANIFEST.json"), "rb").read()))


def cmd_generate(a):
    man = json.load(open(os.path.join(a.work, "LANE_MANIFEST.json")))
    hashes_path = os.path.join(a.work, "REQUEST_HASHES.json")
    approved = None if a.dry_run else json.load(open(hashes_path))
    hashes, preds = {}, {arm: [] for arm in ARMS}
    hard_stop = None  # non-None reason -> HARD STOP: no further model POSTs
    for t in man["tasks"]:
        if hard_stop:
            break
        iid = t["instance_id"]
        for arm in ARMS:
            if hard_stop:
                break
            key = "%s|%s" % (iid, arm)
            out = os.path.join(a.work, "runs", "dry" if a.dry_run else "live", arm, iid)
            if os.path.exists(out):
                raise SystemExit("STOP: %s exists; attempts are never overwritten" % out)
            cmd = [sys.executable, os.path.join(HERE, "generate.py"),
                   "--repo", os.path.join(a.work, "repos", iid),
                   "--request", os.path.join(a.work, "tasks", iid, "request.txt"),
                   "--scope", os.path.join(a.work, "tasks", iid, "scope_%s.txt" % arm),
                   "--out", out, "--model", a.model, "--base-url", a.base_url, "--max-output-tokens", str(a.max_output_tokens),
                   "--max-prompt-chars", str(a.max_prompt_chars), "--instance-id", iid]
            if a.extra_body_json:
                cmd += ["--extra-body-json", a.extra_body_json]
            exp = None
            if a.dry_run:
                cmd.append("--dry-run")
            else:
                exp = approved.get(key)
                if not exp:
                    raise SystemExit(
                        "STOP: no approved REQUEST_SHA256 for %s | %s (REQUEST_HASHES.json missing or out of sync); "
                        "re-run -Stage prepare; no request was sent." % (iid, arm))
                cmd += ["--expect-request-sha256", exp]
            rc = subprocess.run(cmd).returncode
            att = json.load(open(os.path.join(out, "attempt.json")))
            hashes[key] = att.get("request_sha256")
            print("%-8s %-40s %-8s %s (pgm_exit=%d)" % ("DRY" if a.dry_run else "LIVE", iid, arm, att["status"], rc))
            if not a.dry_run and rc != 0:
                if att.get("status") == "REQUEST_SHA_MISMATCH":
                    hard_stop = ("request-hash mismatch on %s|%s: built %s != approved %s "
                                 % (iid, arm, att.get("request_sha256"), exp) +
                                 "(REQUEST_HASHES.json was NOT trusted; the mismatching request was never sent)")
                    break
                if att.get("status") == "HTTP_ERROR" and str(att.get("http_status", "")).startswith("4"):
                    hard_stop = "HTTP 4xx (request rejected, status %s) on %s|%s" % (att.get("http_status"), iid, arm)
                    break
            if not a.dry_run:
                patch = ""
                if att["status"] == "PATCH_READY":
                    patch = open(os.path.join(out, "patch.diff"), encoding="utf-8").read()
                preds[arm].append({"instance_id": iid, "model_name_or_path": "%s|%s" % (a.model, arm),
                                   "model_patch": patch, "attempt_status": att["status"],
                                   "usage": att.get("usage"), "prompt_chars": att.get("prompt_chars")})
                os.makedirs(os.path.join(a.work, "patches", arm), exist_ok=True)
                open(os.path.join(a.work, "patches", arm, iid + ".diff"), "w", newline="\n").write(patch)
    if hard_stop:
        print("\nHARD_STOP=%s" % hard_stop)
        print("STOP: no further model POSTs were sent after the failure. Any attempts already made are preserved")
        print("      under runs/live/ and counted individually; the batch is aborted and NO clean")
        print("      predictions_*.jsonl was written.")
        print("      For REQUEST_SHA_MISMATCH: do NOT edit REQUEST_HASHES.json. Re-run -Stage prepare, compare the")
        print("      new dry-run hashes, fix the input causing the divergence, then generate again from scratch.")
        raise SystemExit("HARD_STOP: %s" % hard_stop)
    if a.dry_run:
        json.dump(hashes, open(hashes_path, "w"), indent=2, sort_keys=True)
        print("REQUEST_HASHES_SHA256=%s  (approve this file before the live run)"
              % sha(open(hashes_path, "rb").read()))
    else:
        for arm in ARMS:
            with open(os.path.join(a.work, "predictions_%s.jsonl" % arm), "w") as f:
                for p in preds[arm]:
                    f.write(json.dumps(p) + "\n")


def cmd_grade(a):
    # Offline, hash-verified grading: the official get_eval_report/get_logs_eval only need
    # {instance_id, repo, version, FAIL_TO_PASS, PASS_TO_PASS}. We build a lightweight spec from
    # the previously saved evaluator-only rows (already on disk, under <priv>/evalonly), so grading
    # needs NO GitHub requirements fetch and can run with --network none in the pinned container.
    from types import SimpleNamespace
    from swebench.harness.grading import get_eval_report
    import swebench.harness.constants as C
    if not getattr(a, "priv", None):
        raise SystemExit("STOP: grade requires --priv (private evaluator-only root)")
    man = json.load(open(os.path.join(a.work, "LANE_MANIFEST.json")))
    rows_src = os.path.join(a.priv, "evalonly", "EVAL_ROWS.json")
    by = {r["instance_id"]: r for r in json.load(open(rows_src))}
    rows = []
    for t in man["tasks"]:
        iid = t["instance_id"]
        r0 = by[iid]
        spec = SimpleNamespace(instance_id=r0["instance_id"], repo=r0["repo"], version=r0["version"],
                               FAIL_TO_PASS=json.loads(r0["FAIL_TO_PASS"]),
                               PASS_TO_PASS=json.loads(r0["PASS_TO_PASS"]))
        attempts = {}
        for arm in ARMS:
            p = os.path.join(a.work, "runs", "live", arm, iid, "attempt.json")
            attempts[arm] = json.load(open(p)) if os.path.exists(p) else None
        for mode in ("PARENT", "GOLD") + ARMS:
            log = os.path.join(a.work, "logs", mode, iid + ".log")
            row = {"instance_id": iid, "mode": mode, "verdict": "NOT_RUN", "f2p_pass": "", "f2p_total": len(spec.FAIL_TO_PASS),
                   "p2p_pass": "", "p2p_total": len(spec.PASS_TO_PASS), "format_status": "", "cost_usd": "", "prompt_tokens": "",
                   "completion_tokens": "", "scope_files": "", "scope_covers_gold": "", "precision": "", "recall": "", "f1": ""}
            if mode in ARMS:
                att = attempts[mode]
                scope = t["bm25_scope"] if mode == "C-BM25" else t["gold_source_files"]
                row["scope_files"] = len(scope)
                gold_set = set(t["gold_source_files"])
                row["scope_covers_gold"] = all(g in scope for g in t["gold_source_files"])
                pred_set = set(scope)
                inter = len(gold_set & pred_set)
                prec = inter / float(len(pred_set)) if pred_set else 0.0
                reco = inter / float(len(gold_set)) if gold_set else 0.0
                f1s = 2 * prec * reco / (prec + reco) if (prec + reco) else 0.0
                row["precision"], row["recall"], row["f1"] = round(prec, 4), round(reco, 4), round(f1s, 4)
                if att:
                    row["format_status"] = att["status"]
                    u = att.get("usage") or {}
                    row["cost_usd"] = u.get("cost", "")
                    row["prompt_tokens"] = u.get("prompt_tokens", "")
                    row["completion_tokens"] = u.get("completion_tokens", "")
                    if att["status"] != "PATCH_READY":
                        row["verdict"] = "FORMAT_FAIL"
            if row["verdict"] == "NOT_RUN" and os.path.exists(log):
                content = open(log, encoding="utf-8-sig", errors="replace").read().replace("\r\n", "\n")
                norm = log + ".lf"
                open(norm, "w", encoding="utf-8", newline="\n").write(content)
                log = norm
                if C.APPLY_PATCH_FAIL in content:
                    row["verdict"] = "APPLY_FAILED"
                else:
                    rep = get_eval_report(spec, {"instance_id": iid, "model_name_or_path": mode, "model_patch": "x"},
                                          log, include_tests_status=True)[iid]
                    st = rep.get("tests_status")
                    if not st:
                        row["verdict"] = "ENV_ERROR"
                    else:
                        row["f2p_pass"] = len(st["FAIL_TO_PASS"]["success"])
                        row["p2p_pass"] = len(st["PASS_TO_PASS"]["success"])
                        if mode == "PARENT":
                            ok = row["f2p_pass"] == 0
                            row["verdict"] = "PARENT_RED" if ok else "PARENT_NOT_RED"
                        elif mode == "GOLD":
                            row["verdict"] = "GOLD_GREEN" if rep["resolved"] else "GOLD_NOT_GREEN"
                        else:
                            row["verdict"] = "RESOLVED" if rep["resolved"] else "UNRESOLVED"
            rows.append(row)
    cols = list(rows[0].keys())
    with open(os.path.join(a.work, "RESULTS.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    valid = {t["instance_id"] for t in man["tasks"]
             if any(r["instance_id"] == t["instance_id"] and r["mode"] == "PARENT" and r["verdict"] == "PARENT_RED" for r in rows)
             and any(r["instance_id"] == t["instance_id"] and r["mode"] == "GOLD" and r["verdict"] == "GOLD_GREEN" for r in rows)}
    todos = sum(float(r["cost_usd"]) for r in rows if r["cost_usd"] not in ("", None))
    lines = ["# EXTERNAL_FEASIBILITY results — SWE-bench Verified, seed %s, n=%s" % (man["seed"], man["n"]), "",
             "Oracle-valid tasks (parent red AND gold green on this machine): %d/%d" % (len(valid), len(man["tasks"])), "",
             "| Arm | Attempts | Format fail | Apply fail | Env error | Resolved (all tasks) | Resolved (oracle-valid) | Sum cost USD |",
             "|---|---|---|---|---|---|---|---|"]
    for arm in ARMS:
        rs = [r for r in rows if r["mode"] == arm]
        cnt = lambda v: sum(1 for r in rs if r["verdict"] == v)
        cost = sum(float(r["cost_usd"]) for r in rs if r["cost_usd"] not in ("", None))
        res_valid = sum(1 for r in rs if r["verdict"] == "RESOLVED" and r["instance_id"] in valid)
        f2p = sum(float(r["f2p_pass"] or 0) for r in rs), sum(float(r["f2p_total"] or 0) for r in rs)
        p2p = sum(float(r["p2p_pass"] or 0) for r in rs), sum(float(r["p2p_total"] or 0) for r in rs)
        lines.append("| %s | %d | %d | %d | %d | %d/%d | %d/%d | %.4f |" % (
            arm, sum(1 for r in rs if r["format_status"]), cnt("FORMAT_FAIL"), cnt("APPLY_FAILED"), cnt("ENV_ERROR"),
            cnt("RESOLVED"), len(rs), res_valid, len(valid), cost))
        lines.append("  F2P pass %d/%d · P2P pass %d/%d · sum cost %.4f USD" % (f2p[0], f2p[1], p2p[0], p2p[1], cost))
    lines += ["", "Full pipeline cost across both arms: %.4f USD (sum of per-attempt usage cost; empty = not billed/not set)" % todos] \
        if todos else ["", "Full pipeline cost: not computed (no per-attempt usage cost recorded)"]
    gold_n = {t["instance_id"]: len(t["gold_source_files"]) for t in man["tasks"]}
    lines += ["", "Scope (change-scope feasibility) precision / recall / F1 per task", "",
              "| instance_id | arm | gold_files | scope_files | precision | recall | F1 | covers_all_gold |"]
    for r in rows:
        if r["mode"] in ARMS:
            lines.append("| %s | %s | %d | %s | %s | %s | %s | %s |" % (
                r["instance_id"], r["mode"], gold_n.get(r["instance_id"], ""), r["scope_files"],
                r["precision"], r["recall"], r["f1"], r["scope_covers_gold"]))
    lines += ["", "Label: EXTERNAL_FEASIBILITY. Not part of the Saleor denominator. One attempt per task per arm.",
              "C-GOLD uses reference-patch files as scope: a diagnostic ceiling, not a deployable method.",
              "C-BM25 and C-GOLD are FEASIBILITY CONTROL selectors (BM25 / gold-file-ceiling); they are NOT RM-CSS.",
              "No RM-CSS implementation is included or claimed."]
    open(os.path.join(a.work, "RESULTS.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("prepare"); p.add_argument("--work", required=True)
    p.add_argument("--priv", required=True)
    p.add_argument("--seed", type=int, default=20261114); p.add_argument("--n", type=int, default=10)
    p.add_argument("--k", type=int, default=5)
    g = sp.add_parser("generate"); g.add_argument("--work", required=True)
    g.add_argument("--model", default="qwen/qwen3-coder"); g.add_argument("--extra-body-json")
    g.add_argument("--max-output-tokens", type=int, default=16384)
    g.add_argument("--max-prompt-chars", type=int, default=800000)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--base-url", default="https://openrouter.ai/api/v1")
    r = sp.add_parser("grade"); r.add_argument("--work", required=True); r.add_argument("--priv", required=True)
    a = ap.parse_args()
    try:
        {"prepare": cmd_prepare, "generate": cmd_generate, "grade": cmd_grade}[a.cmd](a)
    except SystemExit as e:
        # Deliberate STOP guards (HARD_STOP, missing approved input). Propagate a nonzero code so
        # the stage exit is never 0 after a stop.
        code = e.code if isinstance(e.code, int) and e.code != 0 else 1
        print("STOP_EXIT=%s (%s)" % (e.code, a.cmd), file=sys.stderr)
        return code
    except Exception as e:
        print("LANE_EXCEPTION (%s): %r" % (a.cmd, e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
