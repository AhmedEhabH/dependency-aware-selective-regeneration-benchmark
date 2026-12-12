"""Raw/summary exporters (B11).

Deterministic CSV/JSON exporters:
- JSON is written with canonical ordering (sorted keys, LF line endings);
- CSV rows are sorted deterministically with a fixed column order;
- exports always write to a fresh file (never mutate an existing artifact),
  so a deterministic re-export produces byte-identical output.
"""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any


def canonical_json_text(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, indent=1) + "\n"


def export_json(payload: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(canonical_json_text(payload), encoding="utf-8", newline="\n")


def export_jsonl(records: list[Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        json.dumps(rec, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        for rec in records
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:.10g}"
    if isinstance(value, (list, tuple, dict)):
        return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return str(value)


def export_csv(rows: list[dict[str, Any]], columns: list[str], path: Path) -> None:
    """Deterministic CSV export with a fixed column order and sorted rows.

    Rows are sorted by the tuple of their column values, so the output is
    reproducible regardless of input order.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = []
    for row in rows:
        normalized.append({c: _cell_text(row.get(c)) for c in columns})
    normalized.sort(key=lambda r: tuple(r[c] for c in columns))
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    for row in normalized:
        writer.writerow(row)
    path.write_text(buffer.getvalue(), encoding="utf-8", newline="\n")


def export_summary(payload: dict[str, Any], path: Path) -> None:
    export_json(payload, path)


def export_scores_csv(rows: list[dict[str, Any]], path: Path) -> None:
    export_csv(rows, ["task_id", "arm", "robust", "strict", "score_sha256"], path)


def export_evidence_jsonl(evidence_records: list[dict[str, Any]], path: Path) -> None:
    export_jsonl(evidence_records, path)
