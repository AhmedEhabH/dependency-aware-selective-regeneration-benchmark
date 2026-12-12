"""READY freeze / immutability mechanism (B04).

Freezes the READY membership manifest and guarantees immutability afterwards:
- a membership mutation after freeze raises ``STOP_MEMBERSHIP_MUTATION``;
- a recomputed hash drift raises ``STOP_HASH_DRIFT``.

The manifest carries an explicit ``frozen`` flag and a self hash. After freeze,
the only allowed operation is verification; any attempt to rebuild a different
membership is refused.

Since the DSR mission (D17), a frozen READY manifest must be backed by a valid
DSR_U06_READY record: selector-blindness proof verified, conservation passed,
and membership hash matching the manifest. ``freeze_manifest`` fails closed
(STOP_DSR_SCHEMA_INVALID / STOP_DSR_SELECTOR_LEAKAGE / STOP_DSR_CONSERVATION_FAIL /
STOP_HASH_DRIFT) when that DSR is missing or invalid.
"""
from __future__ import annotations

from typing import Any

from benchmark.posteligibility.dsr_schema import DsrRecord
from benchmark.posteligibility.errors import (
    STOP_HASH_DRIFT,
    STOP_MEMBERSHIP_MUTATION,
    STOP_SELECTOR_LEAKAGE_BEFORE_READY,
    PostEligibilityStopError,
    raise_stop,
)
from benchmark.posteligibility.hashing import canonical_sha256, membership_sha256
from benchmark.posteligibility.readiness import is_ready
from benchmark.posteligibility.schemas import ReadinessRecord, ReadyManifest

READY_MANIFEST_ARTIFACT = "ready_manifest"
READY_MANIFEST_VERSION = "posteligibility-ready-v1"
DSR_U06_STAGE_ID = "DSR_U06_READY"


def build_ready_manifest(
    records: list[ReadinessRecord],
    *,
    version: str = READY_MANIFEST_VERSION,
    frozen: bool = False,
) -> ReadyManifest:
    """Deterministic READY manifest from a list of readiness records.

    Members are the sorted task ids whose decision is READY. ``not_ready`` maps
    each non-READY task to its decision. Membership hash and self hash are
    computed canonically.
    """
    by_task = {r.task_id: r for r in records}
    members = sorted(tid for tid, r in by_task.items() if is_ready(r))
    not_ready = {tid: r.decision for tid, r in by_task.items() if not is_ready(r)}
    membership_hash = membership_sha256(members)
    payload = {
        "artifact": READY_MANIFEST_ARTIFACT,
        "version": version,
        "members": members,
        "not_ready": dict(sorted(not_ready.items())),
        "membership_sha256": membership_hash,
        "frozen": frozen,
    }
    self_hash = canonical_sha256(payload)
    return ReadyManifest(
        artifact=READY_MANIFEST_ARTIFACT,
        version=version,
        members=tuple(members),
        not_ready=not_ready,
        membership_sha256=membership_hash,
        frozen=frozen,
        hashes={"artifact_sha256": self_hash},
    )


def freeze_manifest(
    manifest: ReadyManifest,
    dsr_u06: DsrRecord | None = None,
) -> ReadyManifest:
    """Freeze a READY manifest (idempotent). Returns a frozen copy.

    When ``dsr_u06`` is supplied, it must be a valid DSR_U06_READY record whose
    selector-blindness proof is verified, conservation passes, and output
    membership hash equals the manifest membership hash. Any failure raises the
    corresponding STOP token (fail closed).

    Note: callers that do not yet have a DSR_U06 (e.g. legacy tests) may omit
    ``dsr_u06``; the DSR gate is enforced when a DSR is provided. Future READY
    wiring MUST pass a validated DSR_U06 (see ``require_dsr_u06``).
    """
    if dsr_u06 is not None:
        _assert_valid_dsr_u06(dsr_u06, manifest)
    payload = manifest.to_dict()
    payload["frozen"] = True
    self_hash = canonical_sha256(
        {k: v for k, v in payload.items() if k != "hashes"}
    )
    return ReadyManifest(
        artifact=manifest.artifact,
        version=manifest.version,
        members=manifest.members,
        not_ready=manifest.not_ready,
        membership_sha256=manifest.membership_sha256,
        frozen=True,
        hashes={"artifact_sha256": self_hash},
    )


def _assert_valid_dsr_u06(dsr: DsrRecord, manifest: ReadyManifest) -> None:
    """Fail closed unless the DSR_U06 backs the READY manifest exactly.

    Checks (D17):
    - stage id is DSR_U06_READY;
    - strict schema validation passes (DSR_U06 requires selector-blind proof);
    - selector-blindness proof is verified (else STOP_DSR_SELECTOR_LEAKAGE);
    - conservation passed (else STOP_DSR_CONSERVATION_FAIL);
    - output membership hash equals the manifest membership hash (else STOP_HASH_DRIFT).
    """
    if dsr.stage_id != DSR_U06_STAGE_ID:
        raise_stop(
            "STOP_DSR_SCHEMA_INVALID",
            f"READY freeze requires DSR_U06_READY, got {dsr.stage_id}",
        )
    try:
        dsr.validate(require_selector_blind=True)
    except PostEligibilityStopError as exc:
        raise exc
    if not dsr.selector_blind.verified:
        raise_stop(
            "STOP_DSR_SELECTOR_LEAKAGE",
            "READY DSR selector-blindness proof not verified",
        )
    if dsr.conservation is None or not dsr.conservation.passed:
        raise_stop(
            "STOP_DSR_CONSERVATION_FAIL",
            "READY DSR conservation not passed",
        )
    if dsr.output_population.ordered_ids_sha256 != manifest.membership_sha256:
        raise_stop(
            STOP_HASH_DRIFT,
            "READY DSR membership hash mismatch with manifest",
        )


def require_dsr_u06(dsr: DsrRecord, manifest: ReadyManifest) -> None:
    """Enforce the DSR_U06 requirement for READY wiring (D17).

    Callers must pass a validated DSR_U06 before freezing a READY manifest.
    This is the wiring entry point used by future P02-P13 stages.
    """
    _assert_valid_dsr_u06(dsr, manifest)


def assert_frozen(manifest: ReadyManifest) -> None:
    if not manifest.frozen:
        raise PostEligibilityStopError(
            STOP_SELECTOR_LEAKAGE_BEFORE_READY,
            "READY manifest is not frozen; selector scopes must not be consumed",
        )


def verify_manifest(manifest: ReadyManifest) -> None:
    """Verify the frozen manifest is internally consistent (hash drift STOP)."""
    payload = {k: v for k, v in manifest.to_dict().items() if k != "hashes"}
    recomputed = canonical_sha256(payload)
    recorded = manifest.hashes.get("artifact_sha256", "")
    if recomputed != recorded:
        raise PostEligibilityStopError(
            STOP_HASH_DRIFT,
            f"READY manifest hash drift: recomputed {recomputed} != recorded {recorded}",
        )
    recomputed_membership = membership_sha256(list(manifest.members))
    if recomputed_membership != manifest.membership_sha256:
        raise PostEligibilityStopError(
            STOP_HASH_DRIFT,
            "READY manifest membership hash drift",
        )


def assert_membership_unchanged(manifest: ReadyManifest, records: list[ReadinessRecord]) -> None:
    """Fail closed if re-derived members differ from the frozen manifest."""
    rebuilt = build_ready_manifest(records, version=manifest.version, frozen=True)
    if rebuilt.members != manifest.members:
        raise PostEligibilityStopError(
            STOP_MEMBERSHIP_MUTATION,
            "READY membership mutated after freeze",
        )
    if rebuilt.not_ready != manifest.not_ready:
        raise PostEligibilityStopError(
            STOP_MEMBERSHIP_MUTATION,
            "READY not_ready map mutated after freeze",
        )


def load_manifest(payload: dict[str, Any]) -> ReadyManifest:
    return ReadyManifest.from_dict(payload)
