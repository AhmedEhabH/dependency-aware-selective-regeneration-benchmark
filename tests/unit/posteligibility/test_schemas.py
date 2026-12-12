"""Tests for artifact schemas (B01)."""
from __future__ import annotations

import pytest

from benchmark.posteligibility.schemas import (
    PASS,
    OpwsEvidence,
    P2PArtifact,
    P2PTaskSet,
    ReadinessRecord,
    ReadyManifest,
    ScopeRecord,
    TaskIdentity,
    recompute_scope_hash,
)


def test_task_identity_roundtrip() -> None:
    tid = TaskIdentity(task_id="fake-rc-000", repo="saleor", era="py39")
    assert TaskIdentity.from_dict(tid.to_dict()) == tid


def test_task_identity_defaults() -> None:
    tid = TaskIdentity(task_id="fake-rc-001")
    assert tid.repo == "saleor"
    assert tid.era == "py39"


def test_p2p_task_set_roundtrip() -> None:
    ts = P2PTaskSet(task_id="fake-rc-000", node_ids=("a", "b"), defined=True)
    assert P2PTaskSet.from_dict(ts.to_dict()) == ts


def test_p2p_artifact_roundtrip_and_sorted() -> None:
    tasks = [
        P2PTaskSet(task_id="fake-rc-001", node_ids=(), defined=False),
        P2PTaskSet(task_id="fake-rc-002", node_ids=("n2",), defined=True),
    ]
    art = P2PArtifact(
        artifact="p2p_preservation",
        version="posteligibility-p2p-v1",
        scope="fake-world",
        tasks=tuple(sorted(tasks, key=lambda t: t.task_id)),
        membership={"STABLE_P2P": ("fake-rc-002",)},
        hashes={"artifact_sha256": "h"},
    )
    rebuilt = P2PArtifact.from_dict(art.to_dict())
    assert rebuilt == art
    # to_dict must emit tasks sorted by task_id
    assert [t["task_id"] for t in art.to_dict()["tasks"]] == ["fake-rc-001", "fake-rc-002"]


def test_readiness_record_roundtrip() -> None:
    rec = ReadinessRecord(
        task_id="fake-rc-000",
        decision="READY",
        negative_control_valid=True,
        positive_control_resolved=True,
    )
    assert ReadinessRecord.from_dict(rec.to_dict()) == rec


def test_ready_manifest_roundtrip() -> None:
    m = ReadyManifest(
        artifact="ready_manifest",
        version="posteligibility-ready-v1",
        members=("fake-rc-000",),
        not_ready={"fake-rc-001": "NOT_READY_POSITIVE_NOT_RESOLVED"},
        membership_sha256="mh",
        frozen=True,
        hashes={"artifact_sha256": "h"},
    )
    assert ReadyManifest.from_dict(m.to_dict()) == m


def test_scope_record_roundtrip() -> None:
    s = ScopeRecord(task_id="fake-rc-000", arm="arm_a", editable_files=("a.py",))
    assert ScopeRecord.from_dict(s.to_dict()) == s


def test_opws_evidence_roundtrip() -> None:
    e = OpwsEvidence(
        task_id="fake-rc-000",
        arm="arm_a",
        identity="id",
        groups={"C": {"n1": (PASS, PASS, PASS)}},
        evidence_sha256="h",
    )
    assert OpwsEvidence.from_dict(e.to_dict()) == e


def test_recompute_scope_hash_deterministic() -> None:
    assert recompute_scope_hash("t", "a", ["b", "a"]) == recompute_scope_hash("t", "a", ["a", "b"])


def test_import_isolation_no_scientific_threshold() -> None:
    """Schemas must not bake any numeric scientific threshold."""
    import benchmark.posteligibility.schemas as schemas

    src = schemas.__file__
    with open(src, encoding="utf-8") as fh:
        text = fh.read()
    assert "0.05" not in text
    assert "0.10" not in text


@pytest.mark.parametrize("bad_key", ["does_not_exist"])
def test_task_identity_from_dict_fails_closed(bad_key: str) -> None:
    with pytest.raises(KeyError):
        TaskIdentity.from_dict({bad_key: "x"})
