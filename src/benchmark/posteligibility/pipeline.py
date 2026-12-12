"""Fake-world integration pipeline (B12).

Wires the engine together end-to-end over synthetic fixtures:

  tasks -> P2P builder -> selector-blind readiness -> READY freeze ->
  frozen scope loader -> paired alignment -> OPWS evidence -> completeness
  gate -> independent scorer -> paired statistics -> exporters.

The pipeline refuses any real M17 outcome input (``STOP_REAL_M17_OUTCOME_INPUT``)
and never freezes a population, eligibility rule, readiness threshold, or real
result. All inputs must come from the fake-world namespace.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from benchmark.posteligibility.alignment import PairedFrame, align_arms, align_cells
from benchmark.posteligibility.completeness import CompletenessGate
from benchmark.posteligibility.errors import (
    STOP_REAL_M17_OUTCOME_INPUT,
    PostEligibilityStopError,
)
from benchmark.posteligibility.exporters import (
    export_evidence_jsonl,
    export_json,
    export_scores_csv,
    export_summary,
)
from benchmark.posteligibility.fake_world import FakeWorld, is_fake_task_id
from benchmark.posteligibility.opws import DeterministicSyntheticEvaluator
from benchmark.posteligibility.p2p_builder import (
    P2PArtifact,
    build_p2p_artifact,
    build_p2p_task_set,
)
from benchmark.posteligibility.readiness import build_readiness_record
from benchmark.posteligibility.ready_freeze import (
    build_ready_manifest,
    freeze_manifest,
)
from benchmark.posteligibility.schemas import ReadinessRecord
from benchmark.posteligibility.scope_loader import FrozenScopeLoader, build_scope_store
from benchmark.posteligibility.scorer import score_frame
from benchmark.posteligibility.statistics import (
    PairedStatisticsEngine,
    ThresholdRegistry,
)

REAL_M17_MARKERS: tuple[str, ...] = (
    "saleor-rc-",
    "research/wp2/m17_v1",
    "m17_v1",
)


def assert_no_real_m17_input(payload: Any, path: str = "") -> None:
    """Fail closed if any fake-world input carries a real M17 marker.

    The check is conservative: any string value (or path) containing a known
    real-M17 marker raises ``STOP_REAL_M17_OUTCOME_INPUT``.
    """
    if any(marker in path for marker in REAL_M17_MARKERS):
        raise PostEligibilityStopError(
            STOP_REAL_M17_OUTCOME_INPUT, f"real M17 marker in path: {path}"
        )
    if isinstance(payload, dict):
        for k, v in payload.items():
            assert_no_real_m17_input(v, path=str(k))
    elif isinstance(payload, list):
        for item in payload:
            assert_no_real_m17_input(item, path)
    elif isinstance(payload, str):
        for marker in REAL_M17_MARKERS:
            if marker in payload:
                raise PostEligibilityStopError(
                    STOP_REAL_M17_OUTCOME_INPUT,
                    f"real M17 marker '{marker}' in value under {path or '<root>'}",
                )


def assert_fake_world_only(world: FakeWorld) -> None:
    bad = [tid for tid in world.task_ids() if not is_fake_task_id(tid)]
    if bad:
        raise PostEligibilityStopError(
            STOP_REAL_M17_OUTCOME_INPUT, f"non-fake task ids in fake world: {bad}"
        )


@dataclass
class PipelineResult:
    world: FakeWorld
    p2p_artifact: P2PArtifact
    readiness: dict[str, ReadinessRecord]
    ready_manifest: Any
    scope_loader: FrozenScopeLoader
    frame: PairedFrame
    scores: dict[tuple[str, str], Any]
    stats: dict[tuple[str, str], Any]
    out_dir: Path
    exported: list[Path] = field(default_factory=list)


class PostEligibilityPipeline:
    """Runs the full deterministic post-eligibility engine on a fake world."""

    def __init__(self, world: FakeWorld, registry: ThresholdRegistry) -> None:
        assert_fake_world_only(world)
        self._world = world
        self._registry = registry
        self._evaluator = DeterministicSyntheticEvaluator()

    def run(self, out_dir: Path) -> PipelineResult:
        world = self._world
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        # ---- B02: deterministic P2P builder --------------------------------
        task_sets = []
        records_by_task: dict[str, list[dict[str, Any]]] = {}
        for tid in world.task_ids():
            task = world.tasks[tid]
            records = []
            changed_ev = world.changed_evidence(tid)
            unchanged_ev = world.unchanged_evidence(tid)
            for nid, (parent_out, target_out) in zip(
                task.changed_node_ids, changed_ev, strict=True
            ):
                records.append(
                    {"node_id": nid, "parent_outcomes": parent_out, "target_outcomes": target_out}
                )
            for nid, (parent_out, target_out) in zip(
                task.unchanged_node_ids, unchanged_ev, strict=True
            ):
                records.append(
                    {"node_id": nid, "parent_outcomes": parent_out, "target_outcomes": target_out}
                )
            records_by_task[tid] = records
            task_sets.append(build_p2p_task_set(tid, records))
        p2p = build_p2p_artifact(tasks=task_sets, scope="fake-world")
        export_json(p2p.to_dict(), out_dir / "p2p_artifact.json")

        # ---- B03: selector-blind readiness --------------------------------
        readiness: dict[str, ReadinessRecord] = {}
        for tid in world.task_ids():
            c = world.readiness_controls(tid)
            readiness[tid] = build_readiness_record(
                tid,
                negative_control_valid=bool(c["negative_control_valid"]),
                positive_control_resolved=(
                    c["positive_control_resolved"] if c["positive_control_resolved"] is not None else None
                ),
            )
        export_json(
            {tid: r.to_dict() for tid, r in sorted(readiness.items())},
            out_dir / "readiness.json",
        )

        # ---- B04: READY freeze --------------------------------------------
        manifest = build_ready_manifest(list(readiness.values()))
        manifest = freeze_manifest(manifest)
        export_json(manifest.to_dict(), out_dir / "ready_manifest.json")

        # ---- B05: frozen scope loader -------------------------------------
        raw_scopes = {
            (tid, arm): world.scope_files(tid, arm)
            for tid in world.task_ids()
            for arm in world.arms
        }
        store = build_scope_store(raw_scopes)
        loader = FrozenScopeLoader(manifest, store)
        scopes = loader.load_all()
        export_json(
            {f"{t}|{a}": s.to_dict() for (t, a), s in sorted(scopes.items())},
            out_dir / "scopes.json",
        )

        # ---- B06: paired alignment ----------------------------------------
        arm_tasks = {arm: [tid for tid in world.task_ids()] for arm in world.arms}
        frame = align_arms(arm_tasks)

        # ---- B07: OPWS raw evidence (synthetic evaluator) ------------------
        evidence_by_cell: dict[tuple[str, str], Any] = {}
        for tid in world.task_ids():
            for arm in world.arms:
                scope = loader.load(tid, arm)
                groups = world.raw_evidence_groups(tid, arm)
                evidence = self._evaluator.evaluate(
                    task_id=tid,
                    arm=arm,
                    editable_files=list(scope.editable_files),
                    changed_node_ids=list(world.tasks[tid].changed_node_ids),
                    unchanged_node_ids=list(world.tasks[tid].unchanged_node_ids),
                    changed_outcomes=[list(v) for v in groups["C"].values()],
                    unchanged_outcomes=[list(v) for v in groups["U"].values()],
                )
                evidence_by_cell[(tid, arm)] = evidence
        frame = align_cells(frame, evidence_by_cell)
        export_evidence_jsonl(
            [e.to_dict() for e in evidence_by_cell.values()],
            out_dir / "opws_evidence.jsonl",
        )

        # ---- B08: completeness gate ----------------------------------------
        gate = CompletenessGate(frame, evidence_by_cell)
        completion = gate.check()
        export_json(completion.to_dict(), out_dir / "completeness.json")

        # ---- B09: independent scorer ---------------------------------------
        scores = score_frame(evidence_by_cell)
        export_scores_csv([s.to_dict() for s in scores.values()], out_dir / "scores.csv")

        # ---- B10: paired statistics ----------------------------------------
        stats_engine = PairedStatisticsEngine(self._registry)
        stats: dict[tuple[str, str], Any] = {}
        arms = world.arms
        for i in range(len(arms)):
            for j in range(i + 1, len(arms)):
                a, b = arms[i], arms[j]
                rows = [
                    (tid, scores[(tid, a)].robust, scores[(tid, b)].robust)
                    for tid in world.task_ids()
                ]
                stats[(a, b)] = stats_engine.analyze(a, b, rows)
        export_json(
            {f"{a}|{b}": s.to_dict() for (a, b), s in sorted(stats.items())},
            out_dir / "paired_stats.json",
        )

        # ---- B11: summary --------------------------------------------------
        summary = {
            "artifact": "posteligibility_fake_world_summary",
            "seed": world.seed,
            "n_tasks": len(world.task_ids()),
            "arms": list(world.arms),
            "n_ready": len(manifest.members),
            "n_not_ready": len(manifest.not_ready),
            "completeness": completion.to_dict(),
            "stats": {f"{a}|{b}": s.to_dict() for (a, b), s in sorted(stats.items())},
        }
        summary_path = out_dir / "summary.json"
        export_summary(summary, summary_path)

        exported = [
            out_dir / "p2p_artifact.json",
            out_dir / "readiness.json",
            out_dir / "ready_manifest.json",
            out_dir / "scopes.json",
            out_dir / "opws_evidence.jsonl",
            out_dir / "completeness.json",
            out_dir / "scores.csv",
            out_dir / "paired_stats.json",
            summary_path,
        ]
        return PipelineResult(
            world=world,
            p2p_artifact=p2p,
            readiness=readiness,
            ready_manifest=manifest,
            scope_loader=loader,
            frame=frame,
            scores=scores,
            stats=stats,
            out_dir=out_dir,
            exported=exported,
        )
