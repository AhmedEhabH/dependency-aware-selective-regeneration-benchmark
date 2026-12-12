"""Tests for deterministic exporters (B11)."""
from __future__ import annotations

import csv
import json

from benchmark.posteligibility.exporters import (
    canonical_json_text,
    export_csv,
    export_evidence_jsonl,
    export_json,
    export_jsonl,
    export_scores_csv,
)


def test_canonical_json_text_lf() -> None:
    text = canonical_json_text({"b": 1, "a": 2})
    assert text.endswith("\n")
    assert '"a": 2' in text and '"b": 1' in text
    assert "\r" not in text


def test_export_json_deterministic(tmp_path) -> None:
    p1 = tmp_path / "a.json"
    p2 = tmp_path / "b.json"
    export_json({"z": [1, 2], "a": {"k": "v"}}, p1)
    export_json({"a": {"k": "v"}, "z": [1, 2]}, p2)
    assert p1.read_bytes() == p2.read_bytes()
    assert json.loads(p1.read_text(encoding="utf-8")) == {"z": [1, 2], "a": {"k": "v"}}


def test_export_csv_sorted_deterministic(tmp_path) -> None:
    rows = [
        {"task_id": "b", "arm": "arm_a", "robust": True},
        {"task_id": "a", "arm": "arm_a", "robust": False},
    ]
    p = tmp_path / "s.csv"
    export_csv(rows, ["task_id", "arm", "robust"], p)
    content = p.read_text(encoding="utf-8")
    assert content.startswith("task_id,arm,robust\n")
    assert content.index("a,") < content.index("b,")
    assert "false" in content
    assert "true" in content


def test_export_csv_roundtrip(tmp_path) -> None:
    rows = [
        {"task_id": "fake-rc-001", "arm": "arm_a", "robust": True, "strict": False, "score_sha256": "h"},
        {"task_id": "fake-rc-000", "arm": "arm_b", "robust": False, "strict": False, "score_sha256": "g"},
    ]
    p = tmp_path / "scores.csv"
    export_scores_csv(rows, p)
    with open(p, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        parsed = list(reader)
    assert len(parsed) == 2
    assert parsed[0]["task_id"] == "fake-rc-000"
    assert parsed[0]["robust"] == "false"


def test_export_jsonl_deterministic(tmp_path) -> None:
    recs = [{"x": 1}, {"x": 2}]
    p1 = tmp_path / "a.jsonl"
    p2 = tmp_path / "b.jsonl"
    export_jsonl(recs, p1)
    export_evidence_jsonl([{"x": 1}, {"x": 2}], p2)
    assert p1.read_bytes() == p2.read_bytes()
    lines = p1.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert "\r" not in p1.read_text(encoding="utf-8")


def test_export_never_mutates_existing(tmp_path) -> None:
    """Re-exporting to a fresh path produces identical bytes (no in-place edits)."""
    payload = {"n": 3, "items": ["a", "b", "c"]}
    p1 = tmp_path / "one.json"
    p2 = tmp_path / "two.json"
    export_json(payload, p1)
    export_json(payload, p2)
    assert p1.read_bytes() == p2.read_bytes()
