"""Fake-world synthetic fixtures (B12 input).

Deterministic synthetic task universe + per-node evidence, used by the
integration pipeline and all tests. NEVER contains a real M17 task id, real
selector output, real OPWS evidence, or any current qualification outcome.

Task ids use the reserved ``fake-rc-<n>`` namespace so a guard can reject any
real M17 input on sight.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from benchmark.posteligibility.hashing import text_sha256
from benchmark.posteligibility.schemas import FAIL, PASS, STABLE_REPS

FAKE_TASK_NS = "fake-rc-"


@dataclass(frozen=True)
class FakeTask:
    task_id: str
    changed_node_ids: tuple[str, ...]
    unchanged_node_ids: tuple[str, ...]
    gold_files: tuple[str, ...]
    repo_files: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "changed_node_ids": list(self.changed_node_ids),
            "unchanged_node_ids": list(self.unchanged_node_ids),
            "gold_files": list(self.gold_files),
            "repo_files": list(self.repo_files),
        }


@dataclass
class FakeWorld:
    """Deterministic synthetic universe.

    ``seed`` fixes the pseudo-random generation so a given seed always yields
    the same universe. All ids are namespaced under ``fake-rc-``.
    """

    seed: int
    tasks: dict[str, FakeTask] = field(default_factory=dict)
    arms: tuple[str, ...] = ("arm_a", "arm_b")

    def __post_init__(self) -> None:
        if not self.tasks:
            self._build()

    def _build(self) -> None:
        # Deterministic generation driven by sha256(seed|...) so no RNG state.
        rng_seed = self.seed
        n_tasks = 6 + (rng_seed % 3)  # 6..8 tasks
        tasks: dict[str, FakeTask] = {}
        for i in range(n_tasks):
            tid = f"{FAKE_TASK_NS}{i:03d}"
            token = text_sha256(f"{self.seed}|{tid}")
            n_changed = 1 + (int(token[0], 16) % 2)
            n_unchanged = 1 + (int(token[1], 16) % 2)
            changed = tuple(f"{tid}::tests/test_c{n:02d}.py" for n in range(n_changed))
            unchanged = tuple(f"{tid}::tests/test_u{n:02d}.py" for n in range(n_unchanged))
            gold = tuple(f"saleor/app00/mod{n}.py" for n in range(1 + (int(token[2], 16) % 2)))
            repo = tuple(f"saleor/app{n:02d}/mod{n}.py" for n in range(6))
            tasks[tid] = FakeTask(
                task_id=tid,
                changed_node_ids=changed,
                unchanged_node_ids=unchanged,
                gold_files=gold,
                repo_files=repo,
            )
        self.tasks = tasks

    def task_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self.tasks))

    # ---- deterministic per-node evidence -----------------------------------
    def changed_evidence(self, task_id: str) -> list[tuple[list[str], list[str]]]:
        """Per changed node: (parent FAIL 3/3, target PASS 3/3) - a resolvable F2P node."""
        return [([FAIL] * STABLE_REPS, [PASS] * STABLE_REPS) for _ in self.tasks[task_id].changed_node_ids]

    def unchanged_evidence(self, task_id: str) -> list[tuple[list[str], list[str]]]:
        """Per unchanged node: (parent PASS 3/3, target PASS 3/3) - STABLE_P2P."""
        return [([PASS] * STABLE_REPS, [PASS] * STABLE_REPS) for _ in self.tasks[task_id].unchanged_node_ids]

    def readiness_controls(self, task_id: str) -> dict[str, Any]:  # noqa: ARG002
        """Selector-blind readiness controls for a task (all pass in fake world)."""
        return {
            "negative_control_valid": True,
            "positive_control_resolved": True,
        }

    def scope_files(self, task_id: str, arm: str) -> list[str]:
        task = self.tasks[task_id]
        # Deterministic per-arm editable scope: gold files plus a stable subset.
        if arm == "arm_a":
            return sorted(set(task.gold_files))
        return sorted(set(task.gold_files) | {task.repo_files[0] if task.repo_files else "saleor/app00/mod0.py"})

    def raw_evidence_groups(self, task_id: str, arm: str) -> dict[str, dict[str, list[str]]]:  # noqa: ARG002
        """Raw OPWS groups for a cell: all nodes pass (a sufficient scope)."""
        task = self.tasks[task_id]
        changed = {n: [PASS] * STABLE_REPS for n in task.changed_node_ids}
        unchanged = {n: [PASS] * STABLE_REPS for n in task.unchanged_node_ids}
        return {"C": changed, "U": unchanged}


def is_fake_task_id(task_id: str) -> bool:
    return task_id.startswith(FAKE_TASK_NS)
