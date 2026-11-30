"""CSV loading and validation."""
from __future__ import annotations

import csv
import math
from pathlib import Path

from .errors import DataError
from .graph import find_cycle
from .models import Risk, Task

_TASK_COLS = ("task_id", "optimistic", "most_likely", "pessimistic")
_RISK_COLS = ("risk_id", "task_id", "probability", "impact_days")


def _read(path: str | Path, required: tuple[str, ...]) -> list[tuple[int, dict[str, str]]]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        fields = [f.strip() for f in (reader.fieldnames or [])]
        if not fields:
            raise DataError(f"{path}: file is empty")
        missing = [c for c in required if c not in fields]
        if missing:
            raise DataError(f"{path}: missing required columns: {', '.join(missing)}")
        rows = [
            (i, {k.strip(): (v or "").strip() for k, v in row.items() if k})
            for i, row in enumerate(reader, start=2)
        ]
    if not rows:
        raise DataError(f"{path}: no data rows")
    return rows


def _num(row: dict[str, str], col: str, line: int, default: float | None = None) -> float:
    raw = row.get(col, "")
    if raw == "" and default is not None:
        return default
    try:
        val = float(raw)
    except ValueError:
        raise DataError(f"row {line}: {col} is not a number: {raw!r}") from None
    if not math.isfinite(val) or val < 0:
        raise DataError(f"row {line}: {col} must be finite and >= 0, got {raw}")
    return val


def load_tasks(path: str | Path) -> tuple[list[Task], list[str]]:
    """Load and validate tasks.csv.

    Returns:
        The tasks and a list of warnings.

    Raises:
        DataError: On any validation error, with row numbers.
    """
    warnings: list[str] = []
    tasks: list[Task] = []
    seen: set[str] = set()
    for line, row in _read(path, _TASK_COLS):
        tid = row["task_id"]
        if not tid:
            raise DataError(f"row {line}: task_id is empty")
        if tid in seen:
            raise DataError(f"row {line}: duplicate task_id {tid!r}")
        seen.add(tid)
        a = _num(row, "optimistic", line)
        m = _num(row, "most_likely", line)
        b = _num(row, "pessimistic", line)
        if not a <= m <= b:
            raise DataError(f"row {line}: need optimistic <= most_likely <= pessimistic")
        raw = [p.strip() for p in row.get("predecessors", "").split(";") if p.strip()]
        preds = tuple(dict.fromkeys(raw))
        if len(preds) != len(raw):
            warnings.append(f"row {line}: duplicate predecessors dropped")
        tasks.append(Task(tid, row.get("name", ""), preds, a, m, b,
                          _num(row, "cost_fixed", line, 0.0), _num(row, "cost_per_day", line, 0.0)))
    ids = {t.task_id for t in tasks}
    for t in tasks:
        for p in t.predecessors:
            if p == t.task_id:
                raise DataError(f"task {t.task_id!r} depends on itself")
            if p not in ids:
                raise DataError(f"task {t.task_id!r}: unknown predecessor {p!r}")
    cycle = find_cycle({t.task_id: list(t.predecessors) for t in tasks})
    if cycle:
        raise DataError("dependency cycle: " + " -> ".join(cycle))
    det = sum(1 for t in tasks if t.optimistic == t.pessimistic)
    if det:
        warnings.append(f"{det} task(s) have identical estimates and are deterministic")
    return tasks, warnings


def load_risks(path: str | Path, tasks: list[Task]) -> list[Risk]:
    """Load and validate risks.csv against the given tasks."""
    ids = {t.task_id for t in tasks}
    risks: list[Risk] = []
    seen: set[str] = set()
    for line, row in _read(path, _RISK_COLS):
        rid = row["risk_id"]
        if not rid or rid in seen:
            raise DataError(f"row {line}: risk_id is empty or duplicate: {rid!r}")
        seen.add(rid)
        if row["task_id"] not in ids:
            raise DataError(f"row {line}: unknown task_id {row['task_id']!r}")
        p = _num(row, "probability", line)
        if p > 1:
            raise DataError(f"row {line}: probability must be in [0, 1]")
        risks.append(Risk(rid, row["task_id"], p, _num(row, "impact_days", line),
                          row.get("description", "")))
    return risks
