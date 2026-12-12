"""Post-eligibility engine (outcome-independent, deterministic, ZERO API).

Builds and validates the deterministic post-eligibility machinery needed for
future P02-P13 pipeline phases, WITHOUT freezing any population, eligibility,
readiness, threshold, or real result. The engine never creates real READY
membership, never executes real OPWS, and never encodes current M17 V1
outcomes. All fixtures in this package are synthetic/fake-world only.
"""
from benchmark.posteligibility.errors import (
    POSTELIGIBILITY_STOP_TOKENS,
    PostEligibilityStopError,
)
from benchmark.posteligibility.hashing import canonical_sha256

__all__ = [
    "POSTELIGIBILITY_STOP_TOKENS",
    "PostEligibilityStopError",
    "canonical_sha256",
]
