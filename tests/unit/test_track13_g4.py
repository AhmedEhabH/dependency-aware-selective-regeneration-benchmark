"""Synthetic offline validation only. Do NOT execute outside verified WSL2 Docker."""
from __future__ import annotations

from hashlib import sha256
import unittest

from benchmark.track13.contracts import EvidenceItem, ScopeBase, StopGate, legal_path, scope_digest
from benchmark.track13.refine import Addition, ProposedReview, apply_add_only
from benchmark.track13.execution import launch_experiment

D = sha256(b"synthetic").hexdigest()
A = "pkg/first.py"
B = "pkg/second.py"
C = "pkg/third.py"


def base() -> ScopeBase:
    return ScopeBase("SYNTHETIC-ONLY", "a" * 40, D, frozenset((A, B, C)), frozenset((A,)), scope_digest((A,)))


def item(evidence_id: str, path: str, baseline_seen: bool = False) -> EvidenceItem:
    return EvidenceItem(evidence_id, path, D, "2026-01-01T00:00:00Z", D, D, baseline_seen)


class Track13G4Tests(unittest.TestCase):
    def test_relative_paths_reject_traversal(self) -> None:
        for bad in ("../secret", "/absolute", "a/../b", "a\\b", "", "a//b"):
            with self.subTest(bad=bad), self.assertRaises(StopGate):
                legal_path(bad)

    def test_s1_digest_must_match(self) -> None:
        wrong = ScopeBase("SYNTH", "a" * 40, D, frozenset((A,)), frozenset((A,)), D)
        with self.assertRaises(StopGate):
            wrong.static_check()

    def test_model_launcher_always_stops(self) -> None:
        with self.assertRaises(StopGate):
            launch_experiment()

    def test_unverified_parent_proof_stops(self) -> None:
        with self.assertRaises(StopGate):
            apply_add_only(base(), base().s1, ProposedReview(1, (Addition(B, ("e1",)),)), {"e1": item("e1", B)})

    def test_valid_add_only_with_external_proof(self) -> None:
        result = apply_add_only(
            base(), base().s1, ProposedReview(1, (Addition(B, ("e1",)),)),
            {"e1": item("e1", B)}, evidence_proofs_independently_verified=True,
        )
        self.assertEqual(result.selected, frozenset((A, B)))
        self.assertEqual(result.added_files, (B,))
        self.assertFalse(result.stopped)

    def test_reuse_and_baseline_seen_stop(self) -> None:
        with self.assertRaises(StopGate):
            apply_add_only(base(), base().s1, ProposedReview(2, (Addition(B, ("e1",)),)),
                           {"e1": item("e1", B)}, evidence_proofs_independently_verified=True,
                           earlier_evidence_ids=frozenset(("e1",)))
        with self.assertRaises(StopGate):
            apply_add_only(base(), base().s1, ProposedReview(1, (Addition(B, ("e1",)),)),
                           {"e1": item("e1", B, True)}, evidence_proofs_independently_verified=True)

    def test_illegal_deletion_and_universe_stop(self) -> None:
        with self.assertRaises(StopGate):
            apply_add_only(base(), base().s1, ProposedReview(1, (), (A,)),
                           {"e1": item("e1", B)}, evidence_proofs_independently_verified=True)
        with self.assertRaises(StopGate):
            apply_add_only(base(), base().s1, ProposedReview(1, (Addition("hidden/gold.py", ("e1",)),)),
                           {"e1": item("e1", "hidden/gold.py")}, evidence_proofs_independently_verified=True)


if __name__ == "__main__":
    raise SystemExit("STOP: tests must run only in a separately approved WSL2 Docker container")
