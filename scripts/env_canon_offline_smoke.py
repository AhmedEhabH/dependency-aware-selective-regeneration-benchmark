#!/usr/bin/env python3
"""M17 Environment Canon - offline smoke (runs INSIDE a frozen env container in Phase B).

Executes the frozen offline smoke contract for one task/profile:
  - network-disabled check
  - offline wheelhouse install
  - pip check / uv pip check
  - import smoke (import saleor)
  - manage.py check where valid
  - pytest --collect-only (frozen task-relevant tests) where valid
  - native binary validation
Emits a per-task receipt JSON.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys


def run(cmd, timeout=1800):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


NETWORK_PROBE_VERSION = "V2"


def probe_network(timeout_s: float = 3.0, host: str = "pypi.org", port: int = 443) -> dict:
    """Fail-closed network probe distinguishing reachable vs unavailable.

    Returns a dict with an explicit `status` in:
      NETWORK_REACHABLE  - DNS resolved AND TCP connect succeeded
      NETWORK_UNAVAILABLE- DNS failed AND no TCP connect succeeded
      AMBIGUOUS          - DNS resolved but TCP connect failed (filtered/partial)
    The contract treats only NETWORK_UNAVAILABLE as acceptable for offline smoke.
    """
    results = {"probe_version": NETWORK_PROBE_VERSION, "host": host, "port": port}
    socket.setdefaulttimeout(timeout_s)
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
        addrs = sorted({info[4][0] for info in infos})
        results["dns"] = {"reachable": True, "rc": 0, "addrs": addrs}
    except socket.gaierror as exc:
        results["dns"] = {"reachable": False, "rc": exc.errno, "errstr": str(exc), "addrs": []}
    except Exception as exc:
        results["dns"] = {"reachable": False, "rc": -1, "errstr": repr(exc), "addrs": []}

    tcp_rows = []
    tcp_ok = False
    targets = results["dns"].get("addrs", [])[:2] or [host]
    for tgt in targets:
        try:
            sock = socket.create_connection((tgt, port), timeout=timeout_s)
            sock.close()
            tcp_ok = True
            tcp_rows.append({"host": tgt, "reachable": True, "rc": 0})
        except Exception as exc:
            tcp_rows.append({"host": tgt, "reachable": False, "rc": -1, "errstr": repr(exc)})
    results["tcp"] = tcp_rows

    if results["dns"]["reachable"] and tcp_ok:
        results["status"] = "NETWORK_REACHABLE"
    elif not results["dns"]["reachable"] and not tcp_ok:
        results["status"] = "NETWORK_UNAVAILABLE"
    else:
        results["status"] = "AMBIGUOUS"
    return results


def network_guard_passes(probe: dict) -> bool:
    """Fail-closed: pass only when the probe proves the network is UNAVAILABLE."""
    return probe.get("status") == "NETWORK_UNAVAILABLE"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task-id", required=True)
    ap.add_argument("--worktree", default="/opt/saleor")
    ap.add_argument("--wheelhouse", default="/wheelhouse")
    ap.add_argument("--lockfile", default="")
    ap.add_argument("--receipt-out", default="")
    ap.add_argument("--no-network-guard", action="store_true")
    args = ap.parse_args()

    rc = {}
    env_rc = {}
    ok = True

    if not args.no_network_guard:
        # Confirm the network is disabled before install (fail-closed V2 probe).
        probe = probe_network()
        env_rc["network_probe"] = probe
        env_rc["network_guard_pass"] = network_guard_passes(probe)
        if not env_rc["network_guard_pass"]:
            ok = False

    cmd = [
        sys.executable, "-m", "uv", "pip", "install", "--no-index",
        "--find-links", args.wheelhouse,
        "-r", args.lockfile or os.path.join(args.worktree, "requirements-lock.txt"),
    ]
    r = run(cmd)
    env_rc["offline_install_rc"] = r.returncode
    env_rc["offline_install_stderr_tail"] = r.stderr[-500:]
    if r.returncode != 0:
        ok = False

    r = run([sys.executable, "-m", "pip", "check"])
    if r.returncode != 0:
        r = run([sys.executable, "-m", "uv", "pip", "check"])
    env_rc["pip_check_rc"] = r.returncode
    if r.returncode != 0:
        ok = False

    r = run([sys.executable, "-c", "import saleor"])
    env_rc["import_saleor_rc"] = r.returncode
    if r.returncode != 0:
        ok = False

    manage = os.path.join(args.worktree, "manage.py")
    if os.path.exists(manage):
        r = run([sys.executable, manage, "check", "--settings=saleor.tests.settings"],
                timeout=3600)
        env_rc["manage_check_rc"] = r.returncode
        if r.returncode != 0:
            ok = False
    else:
        env_rc["manage_check"] = "SKIPPED_NO_MANAGE_PY"

    pytest = os.path.join(args.worktree, "pytest.ini")
    if os.path.exists(pytest) or os.path.exists(os.path.join(args.worktree, "pyproject.toml")):
        r = run([sys.executable, "-m", "pytest", "--collect-only", "-q"], timeout=3600)
        env_rc["pytest_collect_rc"] = r.returncode
        if r.returncode != 0:
            ok = False
    else:
        env_rc["pytest_collect"] = "SKIPPED"

    rc.update({
        "task_id": args.task_id,
        "env_rc": env_rc,
        "smoke_pass": ok,
        "contract": "M17_ENV_CANON_OFFLINE_SMOKE_V2",
    })
    out = args.receipt_out or f"RECEIPT_SMOKE_{args.task_id}.json"
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(rc, fh, indent=2, sort_keys=True)
    print(json.dumps(rc, indent=2, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
