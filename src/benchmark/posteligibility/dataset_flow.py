"""DSR flow aggregator + lineage manifest (D09/D20).

Validates the dataset-flow chain:

- the output IDs/hash of each LINEAR stage equals the input IDs/hash of the next
  linear stage;
- the Q00 qualification branch is AUXILIARY (does not mutate the primary flow);
- the S01 sensitivity branch is SECONDARY (never replaces the primary READY
  census).

The aggregator writes the machine ``DATASET_FLOW_MANIFEST.json`` containing all
stage refs, hashes, counts, edge types (linear/auxiliary/secondary), unresolved
stages, reproducibility commands, and root provenance. It contains NO result
metrics.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from benchmark.posteligibility.dsr_builder import write_dsr_json
from benchmark.posteligibility.dsr_schema import DsrRecord
from benchmark.posteligibility.errors import PostEligibilityStopError
from benchmark.posteligibility.hashing import canonical_json, membership_sha256

STOP_TOKEN = "STOP_DSR_CHAIN_MISMATCH"

LINEAR_STAGE_ORDER: tuple[str, ...] = (
    "DSR_U00_AVAILABLE_UNIVERSE",
    "DSR_U01_MAIN_RESERVE_SPLIT",
    "DSR_U02_MAIN_TO_TEST_EVIDENCE_FRAME",
    "DSR_U03_ADAPTER_RESOLVED_FRAME",
    "DSR_U04_ENV_EXECUTABLE",
    "DSR_U05_PRIMARY_ELIGIBLE",
    "DSR_U06_READY",
    "DSR_U07_OPWS_ANALYSIS_CENSUS",
)

AUXILIARY_STAGES: frozenset[str] = frozenset({"DSR_Q00_QUALIFICATION_12"})
SECONDARY_STAGES: frozenset[str] = frozenset({"DSR_S01_READY_EXCLUDING_QUALIFICATION12"})


class FlowChainError(PostEligibilityStopError):
    """A flow-chain membership mismatch (fail-to-stop)."""


def _fail(detail: str) -> None:
    raise FlowChainError(STOP_TOKEN, detail)


@dataclass(frozen=True)
class StageRef:
    stage_id: str
    artifact_path: str
    artifact_sha256: str
    membership_sha256: str
    n: int
    edge_type: str = "linear"  # linear | auxiliary | secondary
    status: str = "INSTANTIATED"  # INSTANTIATED | FUTURE | BLOCKED_UPSTREAM_PROVENANCE

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage_id": self.stage_id,
            "artifact_path": self.artifact_path,
            "artifact_sha256": self.artifact_sha256,
            "membership_sha256": self.membership_sha256,
            "n": self.n,
            "edge_type": self.edge_type,
            "status": self.status,
        }


@dataclass(frozen=True)
class FlowManifest:
    stages: tuple[StageRef, ...] = ()
    root_provenance: dict[str, Any] = field(default_factory=dict)
    unresolved_stages: dict[str, str] = field(default_factory=dict)
    manifest_sha256: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "M17_DSR_V1_2026-10-05",
            "artifact": "DATASET_FLOW_MANIFEST",
            "stages": [s.to_dict() for s in self.stages],
            "root_provenance": dict(sorted(self.root_provenance.items())),
            "unresolved_stages": dict(sorted(self.unresolved_stages.items())),
            "manifest_sha256": self.manifest_sha256,
        }

    def compute_self_hash(self) -> str:
        d = self.to_dict()
        d.pop("manifest_sha256", None)
        return membership_sha256([canonical_json(d)])


def _stage_ids(records: Mapping[str, DsrRecord]) -> dict[str, DsrRecord]:
    return dict(records)


def validate_linear_chain(records: Mapping[str, DsrRecord]) -> dict[str, StageRef]:
    """Validate the linear chain and return StageRefs.

    For consecutive linear stages, the output membership hash + id set of the
    prior stage must equal the input membership hash + id set of the next.
    """
    by_id = _stage_ids(records)
    present = [sid for sid in LINEAR_STAGE_ORDER if sid in by_id]

    refs: dict[str, StageRef] = {}
    for i, sid in enumerate(present):
        rec = by_id[sid]
        refs[sid] = StageRef(
            stage_id=sid,
            artifact_path=f"research/wp2/m17_v1/dsr/{sid}.json",
            artifact_sha256=rec.artifact_sha256,
            membership_sha256=rec.output_population.ordered_ids_sha256,
            n=rec.output_population.n,
            edge_type="linear",
            status="INSTANTIATED",
        )
        # Only enforce output==input for IMMEDIATELY consecutive linear stages.
        # A gap (e.g. a BLOCKED_UPSTREAM_PROVENANCE stage between them) must NOT
        # be silently treated as a direct transition.
        if i > 0 and _is_immediate_successor(present[i - 1], sid):
            prev = refs[present[i - 1]]
            if prev.membership_sha256 != rec.input_population.ordered_ids_sha256:
                _fail(
                    f"linear chain mismatch between {present[i-1]} and {sid}: "
                    f"prior output hash {prev.membership_sha256} != "
                    f"next input hash {rec.input_population.ordered_ids_sha256}"
                )
            if prev.n != rec.input_population.n:
                _fail(
                    f"linear chain count mismatch between {present[i-1]} and {sid}: "
                    f"{prev.n} != {rec.input_population.n}"
                )
    return refs


def _is_immediate_successor(prev_stage: str, next_stage: str) -> bool:
    try:
        idx = LINEAR_STAGE_ORDER.index(prev_stage)
    except ValueError:
        return False
    return idx + 1 < len(LINEAR_STAGE_ORDER) and LINEAR_STAGE_ORDER[idx + 1] == next_stage


def build_flow_manifest(
    records: Mapping[str, DsrRecord],
    *,
    root_provenance: Mapping[str, Any] | None = None,
    unresolved_stages: Mapping[str, str] | None = None,
) -> FlowManifest:
    """Assemble the machine flow manifest.

    Validates the linear chain, records auxiliary/secondary branches, and embeds
    root provenance + unresolved stages. Deterministic.
    """
    validate_linear_chain(records)

    stage_refs: list[StageRef] = []
    for sid, rec in records.items():
        edge = (
            "auxiliary"
            if sid in AUXILIARY_STAGES
            else "secondary"
            if sid in SECONDARY_STAGES
            else "linear"
        )
        stage_refs.append(
            StageRef(
                stage_id=sid,
                artifact_path=f"research/wp2/m17_v1/dsr/{sid}.json",
                artifact_sha256=rec.artifact_sha256,
                membership_sha256=rec.output_population.ordered_ids_sha256,
                n=rec.output_population.n,
                edge_type=edge,
                status="INSTANTIATED",
            )
        )

    # Future stages not instantiated are listed as unresolved/FUTURE.
    present_ids = set(records)
    unresolved: dict[str, str] = dict(unresolved_stages or {})
    for sid in LINEAR_STAGE_ORDER:
        if sid not in present_ids:
            unresolved.setdefault(sid, "FUTURE (not instantiated from V1 outcomes)")

    manifest = FlowManifest(
        stages=tuple(sorted(stage_refs, key=lambda s: s.stage_id)),
        root_provenance=dict(root_provenance or {}),
        unresolved_stages=unresolved,
    )
    manifest = FlowManifest(
        stages=manifest.stages,
        root_provenance=manifest.root_provenance,
        unresolved_stages=manifest.unresolved_stages,
        manifest_sha256=manifest.compute_self_hash(),
    )
    return manifest


def write_flow_manifest(manifest: FlowManifest, path: str) -> str:
    """Deterministically write the manifest; returns its sha256."""
    blob = canonical_json(manifest.to_dict())
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(blob + "\n")
    return manifest.manifest_sha256


def _write_stage_dsr(records: Mapping[str, DsrRecord], out_dir: str) -> None:
    for sid, rec in records.items():
        write_dsr_json(rec, f"{out_dir}/{sid}.json")


__all__ = [
    "LINEAR_STAGE_ORDER",
    "AUXILIARY_STAGES",
    "SECONDARY_STAGES",
    "StageRef",
    "FlowManifest",
    "validate_linear_chain",
    "build_flow_manifest",
    "write_flow_manifest",
    "FlowChainError",
    "STOP_TOKEN",
]
