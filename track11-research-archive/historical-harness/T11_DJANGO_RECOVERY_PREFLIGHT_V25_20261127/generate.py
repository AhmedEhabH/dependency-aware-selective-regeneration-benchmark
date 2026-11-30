#!/usr/bin/env python3
"""
generate.py - blind selective-regeneration generator (task-agnostic, stdlib only).

Input  : a parent-commit repository, a change-request text file, a WRITE scope
         (list of editable files) and optionally a READ-ONLY context list.
Action : ONE model call (or a stub file for offline self-tests). The model
         answers with SEARCH/REPLACE edit blocks, never with a unified diff.
Output : the unified diff is produced by git itself, so it is always
         well-formed; every failure mode is recorded and counted.

The generator never reads the working tree: all file text comes from HEAD.
It never writes into the source repository (temp index + temp object dir).

Blindness rule: give this program ONLY parent-time material. It must never be
pointed at a reference commit, gold file list, hidden tests or audit reports.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

GIT = ["git", "-c", "safe.directory=*", "-c", "core.autocrlf=false",
       "-c", "core.quotepath=false"]

SYSTEM_PROMPT = """You are a software engineer making one change to an existing repository.
You are shown a change request and the full current text of the ONLY files you may edit.

Rules:
1. Reply with edit blocks only. No explanations, no unified diffs.
2. Edit block format (exact markers, each marker alone on its line):
@@@ FILE: <path exactly as shown>
<<<<<<< SEARCH
<exact consecutive lines copied from the current file>
=======
<replacement lines>
>>>>>>> REPLACE
3. The SEARCH lines must match the current file exactly, including indentation,
   and must occur exactly once in that file. Add surrounding lines until the
   match is unique. Keep each block as small as possible.
4. Several blocks per file are allowed. They are applied in order.
5. You may edit only the files listed as editable. Read-only context files,
   if any, must not be edited.
6. To create a new file, use its path with an empty SEARCH section.
7. If the change cannot be made correctly without editing a file that is not
   editable, add one line per such file:
@@@ NEED_FILE: <path> | <one-line reason>
   and still give your best edit blocks for the editable files.
8. Do not add or change tests unless a test file is listed as editable."""

RE_FILE = re.compile(r"^@@@\s*FILE:\s*(.+?)\s*$")
RE_NEED = re.compile(r"^@@@\s*NEED_FILE:\s*(.+?)\s*$")
M_SEARCH = "<<<<<<< SEARCH"
M_MID = "======="
M_REPLACE = ">>>>>>> REPLACE"


class Stop(Exception):
    def __init__(self, status, detail):
        Exception.__init__(self, detail)
        self.status = status
        self.detail = detail


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, args, env=None, data=None, check=True):
    p = subprocess.run(GIT + ["-C", repo] + args, input=data, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and p.returncode != 0:
        raise Stop("GIT_ERROR", "git %s -> %s" % (" ".join(args), p.stderr.decode("utf-8", "replace")))
    return p


def norm_path(p):
    p = p.strip().strip("`'\"").replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    if not p or p.startswith("/") or re.match(r"^[A-Za-z]:", p) or ".." in p.split("/"):
        raise Stop("BAD_PATH", "unsafe or empty path: %r" % p)
    return p


def read_list(path):
    out = []
    if not path:
        return out
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                q = norm_path(line)
                if q not in out:
                    out.append(q)
    return out


def head_files(repo):
    raw = git(repo, ["ls-tree", "-r", "-z", "HEAD"]).stdout.decode("utf-8", "surrogateescape")
    files = {}
    for rec in raw.split("\0"):
        if not rec:
            continue
        meta, path = rec.split("\t", 1)
        mode, typ, _ = meta.split(" ")
        if typ == "blob":
            files[path] = mode
    return files


def head_blob(repo, path):
    return git(repo, ["cat-file", "blob", "HEAD:" + path]).stdout


def decode_text(path, data):
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise Stop("NON_UTF8_FILE", "file is not UTF-8 text: %s" % path)


def build_prompt(request, editable, context):
    parts = ["## Change request\n", request.strip(), "\n\n## Editable files (%d)\n" % len(editable)]
    for path, text in editable:
        parts.append("@@@ BEGIN FILE: %s\n%s\n@@@ END FILE: %s\n\n" % (path, text, path))
    if context:
        parts.append("## Read-only context files (%d) - do not edit\n" % len(context))
        for path, text in context:
            parts.append("@@@ BEGIN CONTEXT: %s\n%s\n@@@ END CONTEXT: %s\n\n" % (path, text, path))
    parts.append("Reply now with edit blocks only.")
    return "".join(parts)


def parse_response(text):
    """Strict state machine. Returns (blocks, need_files, stray_line_count)."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    state, cur, blocks, needs, stray = "OUT", None, [], [], 0
    search, repl = [], []
    for n, line in enumerate(lines, 1):
        s = line.strip()
        if state == "OUT":
            m = RE_FILE.match(line)
            if m:
                cur = norm_path(m.group(1))
                continue
            m = RE_NEED.match(line)
            if m:
                body = m.group(1)
                path, _, reason = body.partition("|")
                needs.append({"path": norm_path(path), "reason": reason.strip()})
                continue
            if s == M_SEARCH:
                if cur is None:
                    raise Stop("INVALID_FORMAT", "line %d: SEARCH block before any '@@@ FILE:' header" % n)
                state, search = "SEARCH", []
            elif s == M_REPLACE or s == M_MID:
                raise Stop("INVALID_FORMAT", "line %d: marker %r outside a block" % (n, s))
            elif s:
                stray += 1  # prose or code fences outside blocks are tolerated but counted
        elif state == "SEARCH":
            if line.rstrip() == M_MID:
                state, repl = "REPLACE", []
            elif s in (M_SEARCH, M_REPLACE):
                raise Stop("INVALID_FORMAT", "line %d: marker %r inside SEARCH section" % (n, s))
            else:
                search.append(line)
        else:  # REPLACE
            if s == M_REPLACE:
                blocks.append({"path": cur, "search": search, "replace": repl})
                state = "OUT"
            elif s == M_SEARCH:
                raise Stop("INVALID_FORMAT", "line %d: nested SEARCH inside REPLACE section" % n)
            else:
                repl.append(line)
    if state != "OUT":
        raise Stop("INVALID_FORMAT", "response ended inside an unterminated %s section" % state)
    return blocks, needs, stray


def find_all(lines, sub):
    n = len(sub)
    return [i for i in range(len(lines) - n + 1) if lines[i:i + n] == sub]


class FileState(object):
    def __init__(self, path, data):
        self.path = path
        self.exists = data is not None
        self.orig = data
        text = decode_text(path, data) if data is not None else ""
        crlf, lf = text.count("\r\n"), text.count("\n")
        self.pure_crlf = crlf > 0 and crlf == lf
        if self.pure_crlf:
            text = text.replace("\r\n", "\n")
        self.lines = text.split("\n") if data is not None else None

    def result(self):
        text = "\n".join(self.lines)
        if self.pure_crlf:
            text = text.replace("\n", "\r\n")
        return text.encode("utf-8")


def apply_blocks(blocks, scope, tracked, repo, allow_new):
    """Atomic: any failed in-scope block invalidates the whole attempt.
    Out-of-scope blocks are DENIED before effect and recorded as events."""
    states, denied, applied = {}, [], []
    for k, b in enumerate(blocks, 1):
        path = b["path"]
        if path not in scope:
            denied.append({"block": k, "path": path, "exists_at_parent": path in tracked,
                           "replace_lines": len(b["replace"])})
            continue
        if path not in states:
            states[path] = FileState(path, head_blob(repo, path) if path in tracked else None)
        st = states[path]
        if not b["search"] or all(x == "" for x in b["search"]):
            if st.exists or st.lines is not None:
                raise Stop("EDIT_APPLY_FAILED", "block %d: empty SEARCH on existing file %s" % (k, path))
            if not allow_new:
                raise Stop("EDIT_APPLY_FAILED", "block %d: new file %s but --allow-new-files not set" % (k, path))
            st.lines = list(b["replace"]) + [""]
            applied.append({"block": k, "path": path, "kind": "create"})
            continue
        if st.lines is None:
            raise Stop("EDIT_APPLY_FAILED", "block %d: SEARCH given for non-existent file %s" % (k, path))
        hits = find_all(st.lines, b["search"])
        if len(hits) != 1:
            loose = find_all([x.rstrip() for x in st.lines], [x.rstrip() for x in b["search"]])
            raise Stop("EDIT_APPLY_FAILED",
                       "block %d: SEARCH matched %d times in %s (must be exactly 1); "
                       "diagnostic only: trailing-whitespace-insensitive matches=%d"
                       % (k, len(hits), path, len(loose)))
        i = hits[0]
        st.lines[i:i + len(b["search"])] = b["replace"]
        applied.append({"block": k, "path": path, "kind": "modify", "at_line": i + 1})
    changes = {}
    for path, st in states.items():
        new = st.result()
        if new != st.orig:
            changes[path] = new
    return changes, denied, applied


def build_patch(repo, changes, tracked, tmp):
    """Diff HEAD -> edited content using a throw-away index and object dir."""
    gitdir = git(repo, ["rev-parse", "--absolute-git-dir"]).stdout.decode().strip()

    def env_for(name):
        e = dict(os.environ)
        e["GIT_INDEX_FILE"] = os.path.join(tmp, name)
        e["GIT_OBJECT_DIRECTORY"] = os.path.join(tmp, "objects")
        e["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = os.path.join(gitdir, "objects")
        return e

    os.makedirs(os.path.join(tmp, "objects"), exist_ok=True)
    e1 = env_for("index1")
    git(repo, ["read-tree", "HEAD"], env=e1)
    for path in sorted(changes):
        blob = git(repo, ["hash-object", "-w", "--stdin"], env=e1, data=changes[path]).stdout.decode().strip()
        mode = tracked.get(path, "100644")
        git(repo, ["update-index", "--add", "--cacheinfo", "%s,%s,%s" % (mode, blob, path)], env=e1)
    patch = git(repo, ["diff-index", "--cached", "-p", "--full-index", "HEAD"], env=e1).stdout
    want_tree = git(repo, ["write-tree"], env=e1).stdout.decode().strip()

    # Round trip: apply the patch to a fresh HEAD index and compare trees.
    ppath = os.path.join(tmp, "patch.diff")
    with open(ppath, "wb") as f:
        f.write(patch)
    e2 = env_for("index2")
    git(repo, ["read-tree", "HEAD"], env=e2)
    chk = git(repo, ["apply", "--cached", ppath], env=e2, check=False)
    if chk.returncode != 0:
        raise Stop("PATCH_SELFCHECK_FAILED", chk.stderr.decode("utf-8", "replace"))
    got_tree = git(repo, ["write-tree"], env=e2).stdout.decode().strip()
    if got_tree != want_tree:
        raise Stop("PATCH_SELFCHECK_FAILED", "round-trip tree mismatch %s != %s" % (got_tree, want_tree))
    return patch, want_tree


def call_model(base_url, api_key, payload, timeout):
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, body = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, body = e.code, e.read()
    except Exception as e:  # network failure: still one counted attempt
        status, body = None, repr(e).encode("utf-8")
    return status, body, round(time.time() - t0, 3)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True, help="parent-commit git checkout (read only use)")
    ap.add_argument("--request", required=True, help="text file with the parent-time change request")
    ap.add_argument("--scope", required=True, help="text file: editable paths, one per line")
    ap.add_argument("--context", help="text file: read-only context paths, one per line")
    ap.add_argument("--out", required=True, help="output directory (must not exist or be empty)")
    ap.add_argument("--model", default="qwen/qwen3-coder")
    ap.add_argument("--base-url", default="https://openrouter.ai/api/v1")
    ap.add_argument("--api-key-env", default="OPENROUTER_API_KEY")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--max-output-tokens", type=int, default=8000)
    ap.add_argument("--max-prompt-chars", type=int, default=600000)
    ap.add_argument("--timeout-sec", type=int, default=600)
    ap.add_argument("--extra-body-json", help="JSON file merged into the request body (e.g. provider pinning)")
    ap.add_argument("--allow-new-files", action="store_true", help="in-scope paths that do not exist may be created")
    ap.add_argument("--dry-run", action="store_true", help="build and hash the request, make no call")
    ap.add_argument("--expect-request-sha256", help="refuse to call unless the request hash equals this value")
    ap.add_argument("--stub-response", help="OFFLINE SELF-TEST ONLY: use this file as the model reply")
    ap.add_argument("--instance-id", help="also write predictions.jsonl in SWE-bench format")
    a = ap.parse_args()

    # Custody clawback: refuse to ingest anything that lives beside evaluator-only
    # material. Generation must only ever be given parent-time inputs.
    for inp in ([a.repo, a.request, a.scope] + ([a.context] if a.context else [])):
        ancestors = os.path.abspath(inp).replace("\\", "/").split("/")[:-1]
        if any(x in ("eval", "evalonly", "private", "gold", "hidden") for x in ancestors):
            raise SystemExit("STOP: generator refuses input that lives beside evaluator-only material: %s" % inp)

    os.makedirs(a.out, exist_ok=True)
    if os.listdir(a.out):
        print("STOP: output directory is not empty: %s" % a.out, file=sys.stderr)
        return 2
    manifest = {}

    def save(name, data):
        if isinstance(data, str):
            data = data.encode("utf-8")
        with open(os.path.join(a.out, name), "wb") as f:
            f.write(data)
        manifest[name] = sha256(data)

    att = {"status": None, "detail": None, "source": "STUB_NOT_A_MODEL_RESULT" if a.stub_response else "MODEL",
           "model": a.model, "base_url": a.base_url, "posts": 0, "http_status": None, "finish_reason": None,
           "usage": None, "latency_sec": None, "denied_out_of_scope_edits": [], "need_file_requests": [],
           "applied_blocks": [], "files_changed": [], "patch_sha256": None, "stray_lines_outside_blocks": 0,
           "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    code = 1
    try:
        head = git(a.repo, ["rev-parse", "HEAD"]).stdout.decode().strip()
        att["parent_sha"] = head
        att["worktree_dirty_ignored"] = bool(git(a.repo, ["status", "--porcelain"], check=False).stdout.strip())
        tracked = head_files(a.repo)
        scope = read_list(a.scope)
        context = [p for p in read_list(a.context) if p not in scope]
        if not scope:
            raise Stop("EMPTY_SCOPE", "scope file lists no paths")
        missing = [p for p in scope if p not in tracked]
        if missing and not a.allow_new_files:
            raise Stop("SCOPE_PATH_NOT_AT_PARENT", "not in HEAD (use --allow-new-files to permit creation): %s" % missing)
        bad_ctx = [p for p in context if p not in tracked]
        if bad_ctx:
            raise Stop("CONTEXT_PATH_NOT_AT_PARENT", str(bad_ctx))
        att["scope"], att["context"] = scope, context

        with open(a.request, encoding="utf-8") as f:
            request = f.read()
        editable = [(p, decode_text(p, head_blob(a.repo, p))) for p in scope if p in tracked]
        ctx = [(p, decode_text(p, head_blob(a.repo, p))) for p in context]
        user = build_prompt(request, editable, ctx)
        att["prompt_chars"] = len(SYSTEM_PROMPT) + len(user)
        if att["prompt_chars"] > a.max_prompt_chars:
            raise Stop("CONTEXT_TOO_LARGE", "%d chars > limit %d; no silent truncation"
                       % (att["prompt_chars"], a.max_prompt_chars))

        payload = {"model": a.model, "temperature": a.temperature, "max_tokens": a.max_output_tokens,
                   "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}],
                   "usage": {"include": True}}
        if a.extra_body_json:
            with open(a.extra_body_json, encoding="utf-8") as f:
                payload.update(json.load(f))
        req_bytes = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        save("request.json", req_bytes)
        att["request_sha256"] = manifest["request.json"]

        if a.dry_run:
            raise Stop("DRY_RUN_NO_CALL", "request built and hashed; no model call made")
        if a.expect_request_sha256 and a.expect_request_sha256.lower() != att["request_sha256"]:
            raise Stop("REQUEST_SHA_MISMATCH", "authorized %s but built %s" % (a.expect_request_sha256, att["request_sha256"]))

        if a.stub_response:
            with open(a.stub_response, encoding="utf-8") as f:
                reply = f.read()
        else:
            key = os.environ.get(a.api_key_env)
            if not key:
                raise Stop("NO_API_KEY", "environment variable %s is not set" % a.api_key_env)
            att["posts"] = 1
            status, body, lat = call_model(a.base_url, key, payload, a.timeout_sec)
            att["http_status"], att["latency_sec"] = status, lat
            save("raw_response.json", body)
            if status != 200:
                raise Stop("HTTP_ERROR", "status %s" % status)
            try:
                obj = json.loads(body.decode("utf-8"))
                choice = obj["choices"][0]
                reply = choice["message"]["content"] or ""
                att["finish_reason"] = choice.get("finish_reason")
                att["usage"] = obj.get("usage")
                att["served_model"], att["provider"] = obj.get("model"), obj.get("provider")
            except Exception as e:
                raise Stop("BAD_RESPONSE_JSON", repr(e))
        save("raw_text.txt", reply)
        if att["finish_reason"] == "length":
            raise Stop("TRUNCATED", "finish_reason=length; output cut by max tokens")

        blocks, needs, stray = parse_response(reply)
        att["need_file_requests"], att["stray_lines_outside_blocks"] = needs, stray
        att["blocks_total"] = len(blocks)
        if not blocks:
            raise Stop("NO_EDITS", "reply contains no edit blocks")
        changes, denied, applied = apply_blocks(blocks, set(scope), tracked, a.repo, a.allow_new_files)
        att["denied_out_of_scope_edits"], att["applied_blocks"] = denied, applied
        if not changes:
            raise Stop("EMPTY_PATCH", "no in-scope file content changed (denied=%d)" % len(denied))
        with tempfile.TemporaryDirectory(prefix="selregen_") as tmp:
            patch, tree = build_patch(a.repo, changes, tracked, tmp)
        save("patch.diff", patch)
        att["patch_sha256"], att["result_tree"] = manifest["patch.diff"], tree
        att["files_changed"] = sorted(changes)
        att["status"], att["detail"] = "PATCH_READY", "git-built patch passed round-trip check"
        if a.instance_id:
            save("predictions.jsonl", json.dumps({"instance_id": a.instance_id, "model_name_or_path": a.model,
                                                  "model_patch": patch.decode("utf-8", "surrogateescape")}) + "\n")
        code = 0
    except Stop as s:
        att["status"], att["detail"] = s.status, s.detail
        code = 0 if s.status == "DRY_RUN_NO_CALL" else 1
    save("attempt.json", json.dumps(att, indent=2, sort_keys=True))
    with open(os.path.join(a.out, "manifest.sha256.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
    print("ATTEMPT_STATUS=%s | %s" % (att["status"], att["detail"]))
    return code


if __name__ == "__main__":
    sys.exit(main())
