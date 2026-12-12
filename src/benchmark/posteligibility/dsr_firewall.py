"""Selector-blindness firewall (D06).

Prevents pre-READY dataset stages from reading known RM-CSS / Agent
prediction/scope artifacts. The forbidden-path registry is explicit and tested;
future selector paths are supplied through an injection/config interface, never
guessed inside this module.

The firewall FAILS CLOSED: if a forbidden path is read before READY is frozen,
it raises ``STOP_DSR_SELECTOR_LEAKAGE``.
"""
from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

from benchmark.posteligibility.errors import PostEligibilityStopError

STOP_TOKEN = "STOP_DSR_SELECTOR_LEAKAGE"

# Selector-armed pipeline phases. Stages listed here MUST NOT read selector
# outputs.
PRE_READY_STAGES = frozenset(
    {
        "DSR_U00_AVAILABLE_UNIVERSE",
        "DSR_U01_MAIN_RESERVE_SPLIT",
        "DSR_U02_MAIN_TO_TEST_EVIDENCE_FRAME",
        "DSR_U03_ADAPTER_RESOLVED_FRAME",
        "DSR_Q00_QUALIFICATION_12",
        "DSR_U04_ENV_EXECUTABLE",
        "DSR_U05_PRIMARY_ELIGIBLE",
    }
)

# Frozen selector artifacts whose READ is forbidden before READY freeze.
# This registry is explicit: every entry was verified to exist as a frozen
# RM-CSS / Agent prediction or scope artifact.
FORBIDDEN_SELECTOR_PATHS: tuple[str, ...] = (
    # RM-CSS per-task predictions (WP1a primary selector arm)
    "research/wp1a/sip_rmcss_per_task_predictions.json",
    "research/wp1a/rmcss_per_task_predictions.json",
    # Agent (SIP) per-task predictions (WP1a)
    "research/wp1a/sip_predictions.json",
    # WP1b MAIN run selector outputs
    "research/wp1b/main-297-2026-09-22/wp1b_agent_predictions.json",
    "research/wp1b/main-297-2026-09-22/agent_run_records.jsonl",
    "research/wp1b/variance-15x3-2026-09-22/wp1b_agent_predictions.json",
    "research/wp1b/variance-15x3-2026-09-22/agent_run_records.jsonl",
    # Selector scopes (post-READY wiring inputs; never pre-READY)
    "research/wp2/m17_v1/adapter/selector_scopes.json",
)

# Path fragment keywords treated as selector-armed (defense in depth).
_FORBIDDEN_FRAGMENTS: tuple[str, ...] = (
    "wp1b_agent_predictions",
    "rmcss_per_task_predictions",
    "agent_run_records",
    "sip_predictions",
    "sip_rmcss_per_task",
    "rmcss_prediction",
    "sip_prediction",
    "selector_scopes",
)


class SelectorLeakageError(PostEligibilityStopError):
    """A pre-READY stage tried to read a selector artifact (fail-to-stop)."""


def _fail(detail: str) -> None:
    raise SelectorLeakageError(STOP_TOKEN, detail)


def normalize(path: str | Path) -> str:
    """Normalize a path to a forward-slash relative form for matching."""
    p = Path(path).as_posix()
    return p.replace("\\", "/").lstrip("./")


def forbidden_paths() -> tuple[str, ...]:
    """Return the current explicit forbidden-path registry (frozen defaults)."""
    return FORBIDDEN_SELECTOR_PATHS


def assert_path_allowed(
    path: str | Path,
    *,
    stage_id: str,
    extra_forbidden: Iterable[str] = (),
) -> None:
    """Fail closed if ``path`` matches the forbidden selector registry.

    ``extra_forbidden`` injects future selector paths without modifying the
    frozen registry (D06 requirement: injection/config interface, not guesses).

    Raises ``STOP_DSR_SELECTOR_LEAKAGE`` when:
    - the stage is pre-READY and the path is in the forbidden registry, or
    - the path contains a forbidden fragment keyword.
    """
    norm = normalize(path)

    if stage_id in PRE_READY_STAGES:
        for fp in (*forbidden_paths(), *extra_forbidden):
            if norm == normalize(fp) or norm.startswith(normalize(fp) + "/"):
                _fail(
                    f"selector artifact read attempted in pre-READY stage {stage_id}: {norm}"
                )
        for frag in _FORBIDDEN_FRAGMENTS:
            if frag in norm:
                _fail(
                    f"selector-shaped path read attempted in pre-READY stage "
                    f"{stage_id}: {norm} (fragment {frag!r})"
                )


def allowed_provenance_path(
    path: str | Path,
    *,
    stage_id: str,
    extra_forbidden: Iterable[str] = (),
) -> bool:
    """Return True iff the path is an allowed provenance artifact (no raise)."""
    try:
        assert_path_allowed(path, stage_id=stage_id, extra_forbidden=extra_forbidden)
        return True
    except SelectorLeakageError:
        return False
    except PostEligibilityStopError:
        return False


def guarded_open(
    path: str | Path,
    *,
    stage_id: str,
    extra_forbidden: Iterable[str] = (),
) -> None:
    """Guard-style check before opening a file in a DSR stage.

    Fails closed (STOP_DSR_SELECTOR_LEAKAGE) if the path is a selector artifact
    and the stage is pre-READY. Intended to be called before any read in a DSR
    stage adapter.
    """
    assert_path_allowed(path, stage_id=stage_id, extra_forbidden=extra_forbidden)


def env_forbidden_paths() -> list[str]:
    """Read extra forbidden paths from the environment (config interface).

    Reads comma-separated ``M17_DSR_FORBIDDEN_PATHS``. This is the documented
    injection point for future selector paths. Returns [] when unset.
    """
    raw = os.environ.get("M17_DSR_FORBIDDEN_PATHS", "")
    if not raw:
        return []
    return [p.strip() for p in raw.split(",") if p.strip()]


__all__ = [
    "STOP_TOKEN",
    "PRE_READY_STAGES",
    "FORBIDDEN_SELECTOR_PATHS",
    "SelectorLeakageError",
    "forbidden_paths",
    "assert_path_allowed",
    "allowed_provenance_path",
    "guarded_open",
    "env_forbidden_paths",
    "normalize",
]
