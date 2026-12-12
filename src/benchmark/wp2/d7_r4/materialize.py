"""D7_R4 Linux-faithful task tree materialization (ADDITIVE, network-free).

Mission: M17_ENV_CANON_D7_R4_MULTI_ERA_FULL_144

The predecessor census established that Windows/NTFS materialization skips
NTFS-invalid Git paths (VCR test cassettes under 38 tasks).  For real
calibration and Full-D7 execution the authoritative worktree MUST be a
Linux-faithful tree.

This module materializes a target commit's tree from LOCAL git objects
(read-only ``git ls-tree`` + ``git cat-file --batch`` raw blob transport,
exactly as ``source_fidelity_r1`` does) preserving:

  * exact path names (including NTFS-invalid characters),
  * exact blob bytes (no CRLF conversion, no text filters),
  * executable bits (mode 100755 -> 0o755),
  * completeness (no omitted files).

It FAILS CLOSED on:

  * missing target commit,
  * missing blob,
  * empty/absent tree,
  * a post-materialization tree-hash mismatch (if ``expected_tree_sha256`` is
    supplied).

No network access.  The output is a plain directory tree (dest_dir) which may
be mounted into a Linux container/volume; ``linux_archive_tar`` additionally
emits a ``git archive --format=tar`` stream (Linux-faithful by construction,
preserving exec bits and odd path names) for on-demand container-side
materialization.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
from typing import Any

TREE_NOT_READABLE = "TREE_NOT_READABLE"
TREE_EMPTY = "TREE_EMPTY"
TREE_BLOB_MISSING = "TREE_BLOB_MISSING"
TREE_COMMIT_MISSING = "TREE_COMMIT_MISSING"
TREE_HASH_MISMATCH = "TREE_HASH_MISMATCH"


class MaterializationError(Exception):
    """FAIL-CLOSED materialization error."""


def _git_text(repo_dir: str, git_bin: str, *args: str) -> str:
    proc = subprocess.run(
        [git_bin, "-C", str(repo_dir), *args],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise MaterializationError(
            f"git {args[0] if args else ''} failed in {repo_dir}: "
            f"{proc.stderr.decode('utf-8', 'replace').strip()[:300]}"
        )
    return proc.stdout.decode("utf-8", errors="replace")


def tree_entries(repo_dir: str, target_commit: str, git_bin: str = "git") -> list[tuple[str, str, str]]:
    """Return [(mode, fullpath, blob_sha1)] for every blob in the commit tree.

    Raises MaterializationError when the commit is missing (FAIL CLOSED).
    """
    ls = subprocess.run(
        [git_bin, "-C", str(repo_dir), "ls-tree", "-r", "-z", target_commit],
        capture_output=True,
        check=False,
    )
    if ls.returncode != 0:
        raise MaterializationError(
            f"TREE_COMMIT_MISSING: commit {target_commit} not readable in {repo_dir}: "
            f"{ls.stderr.decode('utf-8', 'replace').strip()[:300]}"
        )
    out = ls.stdout
    entries: list[tuple[str, str, str]] = []
    for record in out.split(b"\0"):
        if not record:
            continue
        text = record.decode("utf-8", errors="replace")
        meta, _, full = text.partition("\t")
        mode, _type, blob_sha = meta.split()
        if _type == "blob":
            entries.append((mode, full, blob_sha))
    if not entries:
        raise MaterializationError(
            f"TREE_EMPTY: commit {target_commit} has no blobs in {repo_dir}"
        )
    return entries


def _cat_file_batch(repo_dir: str, git_bin: str, blob_shas: list[str]) -> dict[str, bytes]:
    unique = list(dict.fromkeys(blob_shas))
    payload = "".join(f"{sha}\n" for sha in unique).encode("ascii")
    proc = subprocess.run(
        [git_bin, "-C", str(repo_dir), "cat-file", "--batch"],
        input=payload,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise MaterializationError(
            f"TREE_BLOB_MISSING: git cat-file --batch failed in {repo_dir}: "
            f"{proc.stderr.decode('utf-8', 'replace').strip()[:300]}"
        )
    out = proc.stdout
    contents: dict[str, bytes] = {}
    pos = 0
    for sha in unique:
        header_end = out.index(b"\n", pos)
        header = out[pos:header_end].decode("ascii")
        _sha, _type, size_s = header.split()
        if _type == "missing":
            raise MaterializationError(f"TREE_BLOB_MISSING: blob {sha} missing")
        size = int(size_s)
        start = header_end + 1
        contents[sha] = out[start : start + size]
        pos = start + size + 1
    return contents


def canonical_tree_hash(per_file: dict[str, str]) -> str:
    """Deterministic canonical tree hash (same as source_fidelity_r1)."""
    digest = hashlib.sha256()
    for key in sorted(per_file):
        digest.update(key.encode("utf-8"))
        digest.update(b"\0")
        digest.update(per_file[key].encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


def materialize_tree(
    repo_dir: str,
    target_commit: str,
    dest_dir: str,
    git_bin: str = "git",
    expected_tree_sha256: str | None = None,
) -> dict[str, Any]:
    """Materialize a commit tree to ``dest_dir`` from local git objects.

    Raw blob bytes only (no filters), exact paths, exec bits preserved, no
    omitted files.  FAILS CLOSED on missing commit/blob, empty tree, and (when
    supplied) tree-hash mismatch.
    """
    entries = tree_entries(repo_dir, target_commit, git_bin)
    blob_contents = _cat_file_batch(repo_dir, git_bin, [e[2] for e in entries])

    os.makedirs(dest_dir, exist_ok=True)
    per_file: dict[str, str] = {}
    total_size = 0
    n_exec = 0
    for mode, full, blob_sha in entries:
        dest = os.path.join(dest_dir, full)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        raw = blob_contents[blob_sha]
        with open(dest, "wb") as fh:
            fh.write(raw)
        if mode == "100755":
            os.chmod(dest, 0o755)
            n_exec += 1
        per_file[f"{mode} {full}"] = hashlib.sha256(raw).hexdigest()
        total_size += len(raw)

    tree_sha256 = canonical_tree_hash(per_file)
    if expected_tree_sha256 is not None and tree_sha256 != expected_tree_sha256:
        raise MaterializationError(
            f"TREE_HASH_MISMATCH: expected {expected_tree_sha256} got {tree_sha256}"
        )
    return {
        "target_commit": target_commit,
        "file_count": len(per_file),
        "size_bytes": total_size,
        "n_exec": n_exec,
        "tree_sha256": tree_sha256,
        "materialized": True,
        "dest_dir": dest_dir,
    }


def linux_archive_tar(
    repo_dir: str,
    target_commit: str,
    git_bin: str = "git",
) -> bytes:
    """Linux-faithful ``git archive --format=tar`` stream for a commit.

    Git archive preserves exec bits, path names (including NTFS-invalid) and
    exact blob bytes by construction; it never consults the network.  FAILS
    CLOSED when the commit is missing or the archive fails.
    """
    proc = subprocess.run(
        [git_bin, "-C", str(repo_dir), "archive", "--format=tar", target_commit],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise MaterializationError(
            f"TREE_COMMIT_MISSING: git archive failed for {target_commit}: "
            f"{proc.stderr.decode('utf-8', 'replace').strip()[:300]}"
        )
    if not proc.stdout:
        raise MaterializationError(f"TREE_EMPTY: git archive returned no bytes for {target_commit}")
    return proc.stdout


def verify_tree_bytes(
    repo_dir: str,
    target_commit: str,
    materialized_dir: str,
    git_bin: str = "git",
) -> dict[str, Any]:
    """Verify a materialized directory is byte-identical to the git tree."""
    entries = tree_entries(repo_dir, target_commit, git_bin)
    per_file: dict[str, str] = {}
    missing: list[str] = []
    for mode, full, blob_sha in entries:
        dest = os.path.join(materialized_dir, full)
        if not os.path.isfile(dest):
            missing.append(full)
            continue
        raw = open(dest, "rb").read()
        per_file[f"{mode} {full}"] = hashlib.sha256(raw).hexdigest()
    observed = canonical_tree_hash(per_file)
    expected = canonical_tree_hash(
        {f"{mode} {full}": _sha for mode, full, _sha in entries}
    )
    return {
        "byte_identical": (observed == expected) and not missing,
        "missing_files": sorted(missing),
        "n_files": len(entries),
        "n_missing": len(missing),
        "tree_sha256_materialized": observed,
        "tree_sha256_git": expected,
    }
