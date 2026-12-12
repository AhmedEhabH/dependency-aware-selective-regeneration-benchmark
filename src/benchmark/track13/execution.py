"""Deliberately disabled experimental launcher for G4 authoring-only scope."""
from __future__ import annotations

from .contracts import StopGate


def launch_experiment(*_args: object, **_kwargs: object) -> None:
    raise StopGate(
        "TRACK13_G4_STOP: no signed task/budget approval; "
        "ENV_ISOLATION=UNVERIFIED; live model/test experiments forbidden"
    )
