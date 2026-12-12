"""Pure, label-blind ADD-only scope refinement (NO model inference)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from .contracts import EvidenceItem, ScopeBase, StopGate, legal_path


@dataclass(frozen=True, slots=True)
class Addition:
    path: str
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ProposedReview:
    round_number: int  # Additional review 1 -> N2; 2 -> N3
    additions: tuple[Addition, ...]
    deletions: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ReviewResult:
    selected: frozenset[str]
    used_evidence_ids: frozenset[str]
    added_files: tuple[str, ...]
    stopped: bool
    reason: str


def apply_add_only(
    base: ScopeBase,
    current: frozenset[str],
    proposal: ProposedReview,
    packet: Mapping[str, EvidenceItem],
    *,
    evidence_proofs_independently_verified: bool = False,
    earlier_evidence_ids: frozenset[str] = frozenset(),
) -> ReviewResult:
    """Apply a future proposal only after an *external* proof-verifier passes.

    The proof flag must come from a separate trusted verifier, never an LLM
    response or a value copied from an evidence packet. No scorer is reachable.
    """
    base.static_check()
    if not evidence_proofs_independently_verified:
        raise StopGate("parent/as-of evidence proofs not independently verified")
    if proposal.round_number not in (1, 2):
        raise StopGate("only review rounds 1 and 2 are defined")
    if proposal.deletions:
        raise StopGate("deletions forbidden in ADD-only arms")
    if not base.s1 <= current <= base.legal_universe:
        raise StopGate("current scope violates frozen S1/legal universe")
    if len(packet) != len(set(packet)):
        raise StopGate("duplicate evidence identifiers")
    for eid, item in packet.items():
        if eid != item.evidence_id:
            raise StopGate("evidence ID mismatch")
        item.static_check()
    if not packet:
        return ReviewResult(current, frozenset(), (), True, "NO_NEW_EVIDENCE")
    if not any(not item.baseline_seen and eid not in earlier_evidence_ids
               for eid, item in packet.items()):
        raise StopGate("packet has no novel parent-visible evidence")
    used: set[str] = set()
    added: set[str] = set()
    seen_proposal_paths: set[str] = set()
    for addition in proposal.additions:
        p = legal_path(addition.path)
        if p in seen_proposal_paths:
            raise StopGate("duplicate proposed path")
        seen_proposal_paths.add(p)
        if p not in base.legal_universe:
            raise StopGate("proposed path outside legal universe")
        if not addition.evidence_ids:
            raise StopGate("every proposed addition requires evidence IDs")
        for eid in addition.evidence_ids:
            if eid in earlier_evidence_ids:
                raise StopGate("reused evidence from prior review")
            if eid not in packet or packet[eid].candidate_path != p:
                raise StopGate("unmatched evidence reference")
            if packet[eid].baseline_seen:
                raise StopGate("evidence already seen by N1")
            used.add(eid)
        if p not in current:
            added.add(p)
    return ReviewResult(
        selected=current | frozenset(added),
        used_evidence_ids=frozenset(used),
        added_files=tuple(sorted(added)),
        stopped=not added,
        reason="NO_ADDITIONS" if not added else "VALIDATED_ADDITIONS",
    )
