from __future__ import annotations

import importlib.util
import socket
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "scripts"
_SPEC = importlib.util.spec_from_file_location(
    "env_canon_offline_smoke", SCRIPTS_DIR / "env_canon_offline_smoke.py"
)
_MOD = importlib.util.module_from_spec(_SPEC)
sys.modules["env_canon_offline_smoke"] = _MOD
assert _SPEC.loader is not None
_spec = _SPEC
_spec.loader.exec_module(_MOD)


class _FakeAddrInfo:
    def __init__(self, host: str):
        self._host = host

    def __getitem__(self, key):
        if key == 0:
            return socket_family
        if key == 1:
            return socket_type
        if key == 2:
            return socket_proto
        if key == 3:
            return ""
        if key == 4:
            return (self._host, 443)


socket_family = 2  # AF_INET
socket_type = 1  # SOCK_STREAM
socket_proto = 6  # TCP


def _load_module():
    return _MOD


def test_static_contract_masks_old_probe(monkeypatch):
    """Static contract: the old `getent ... || true` masking must be gone."""
    src = Path(SCRIPTS_DIR / "env_canon_offline_smoke.py").read_text(encoding="utf-8")
    assert "getent" not in src
    assert "|| true" not in src
    assert "NETWORK_REACHABLE" in src
    assert "NETWORK_UNAVAILABLE" in src
    assert "AMBIGUOUS" in src
    assert "network_guard_passes" in src


def test_network_reachable_fails_closed(monkeypatch):
    """Case A: DNS resolves and TCP connects => NETWORK_REACHABLE => guard FAILS."""
    mod = _load_module()
    monkeypatch.setattr(
        "socket.getaddrinfo",
        lambda host, port, proto=0: [_FakeAddrInfo("10.0.0.1")],
    )
    monkeypatch.setattr(
        "socket.create_connection",
        lambda addr, timeout=3.0: _FakeSocket(),
    )
    probe = mod.probe_network(timeout_s=1.0)
    assert probe["status"] == "NETWORK_REACHABLE"
    assert mod.network_guard_passes(probe) is False


def test_network_unavailable_passes(monkeypatch):
    """Case B: DNS fails (gaierror) and TCP fails => NETWORK_UNAVAILABLE => guard PASSES."""
    mod = _load_module()

    def _fail_getaddrinfo(host, port, proto=0):
        raise socket.gaierror(11001, "getaddrinfo failed")

    monkeypatch.setattr("socket.getaddrinfo", _fail_getaddrinfo)
    monkeypatch.setattr(
        "socket.create_connection",
        lambda addr, timeout=3.0: (_ for _ in ()).throw(
            socket.error("Network is unreachable")
        ),
    )
    probe = mod.probe_network(timeout_s=1.0)
    assert probe["status"] == "NETWORK_UNAVAILABLE"
    assert mod.network_guard_passes(probe) is True


def test_ambiguous_fails_closed(monkeypatch):
    """DNS resolves but TCP fails => AMBIGUOUS => guard FAILS (conservative)."""
    mod = _load_module()
    monkeypatch.setattr(
        "socket.getaddrinfo",
        lambda host, port, proto=0: [_FakeAddrInfo("10.0.0.1")],
    )
    monkeypatch.setattr(
        "socket.create_connection",
        lambda addr, timeout=3.0: (_ for _ in ()).throw(
            socket.error("Connection timed out")
        ),
    )
    probe = mod.probe_network(timeout_s=1.0)
    assert probe["status"] == "AMBIGUOUS"
    assert mod.network_guard_passes(probe) is False


class _FakeSocket:
    def close(self):
        pass
