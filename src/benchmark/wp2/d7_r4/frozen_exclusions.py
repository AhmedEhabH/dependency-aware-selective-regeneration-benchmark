"""D7_R4 frozen-authority runtime exclusions (ADDITIVE).

Mission: M17_ENV_CANON_D7_R4_MULTI_ERA_FULL_144

Loads FROZEN owner-authorized non-runtime artifact exclusions that the R4
closure derivation MUST apply (they are already-frozen local evidence, never a
new scientific rule):

  * D4_CODECOV_NONRUNTIME_EXCLUSION_AMENDMENT_R5.json — codecov 2.1.x versions
    are classified NON_RUNTIME_DEV_CI_TOOL_EXCLUDED (authorized AHMED R5
    section 11).  The frozen required-closure audit (D7_REQUIRED_CLOSURE_AUDIT
    / _R1) has ZERO units requiring codecov.

These exclusions are applied by name+version only (generic, no task-ID special
case).  Any exclusion record with an unknown schema FAILS CLOSED.
"""
from __future__ import annotations

import json
import os
from typing import Any

from packaging.utils import canonicalize_name


class FrozenExclusionError(Exception):
    """FAIL-CLOSED error for an invalid frozen exclusion record."""


def load_codecov_exclusion(
    amendment_path: str,
) -> set[tuple[str, str]]:
    """Return {(canonical_name, version)} excluded by the frozen codecov
    amendment.  FAILS CLOSED when the frozen amendment schema is unexpected."""
    with open(amendment_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    classification = data.get("classification")
    if classification != "NON_RUNTIME_DEV_CI_TOOL_EXCLUDED":
        raise FrozenExclusionError(
            f"unexpected frozen classification {classification!r} (FAIL CLOSED)"
        )
    versions = data.get("affected_versions")
    if not isinstance(versions, list) or not versions:
        raise FrozenExclusionError(
            "frozen codecov amendment has no affected_versions (FAIL CLOSED)"
        )
    out = set()
    for v in versions:
        if not isinstance(v, str):
            raise FrozenExclusionError(
                f"frozen codecov amendment has non-str version {v!r} (FAIL CLOSED)"
            )
        out.add((canonicalize_name("codecov"), v.lower()))
    return out


def frozen_exclusions_for(
    exclusions: dict[str, Any],
    runtime_pins: list[str],
) -> tuple[list[str], list[dict[str, str]]]:
    """Apply frozen (name, version) exclusions to a runtime pin list.

    Returns (kept_pins, excluded_records).  Matching is by canonical name +
    exact version only (no substitution, no relaxation).
    """
    kept: list[str] = []
    excluded: list[dict[str, str]] = []
    for pin in runtime_pins:
        if "==" not in pin:
            kept.append(pin)
            continue
        pname, pver = pin.split("==", 1)
        if (canonicalize_name(pname), pver.lower()) in exclusions:
            excluded.append(
                {"pin": pin, "reason": "FROZEN_NON_RUNTIME_DEV_CI_TOOL_EXCLUDED"}
            )
        else:
            kept.append(pin)
    return kept, excluded
