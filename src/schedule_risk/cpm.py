"""Deterministic critical path method."""
from __future__ import annotations

from dataclasses import dataclass

from .distributions import pert_mean, triangular_mean
from .graph import topological_order
from .models import Task

TOL = 1e-9


@dataclass(frozen=True)
class CpmRow:
    """CPM values for one task."""

    task_id: str
    duration: float
    es: float
    ef: float
    ls: float
    lf: float
    total_float: float
    free_float: float
    critical: bool


@dataclass(frozen=True)
class CpmResult:
    """Deterministic schedule."""

    rows: dict[str, CpmRow]
    order: list[str]
    duration: float

    @property
    def critical_tasks(self) -> list[str]:
        """Critical task ids in topological order."""
        return [t for t in self.order if self.rows[t].critical]


def task_duration(t: Task, basis: str, distribution: str = "pert") -> float:
    """Duration of a task under a deterministic basis."""
    if basis == "optimistic":
        return t.optimistic
    if basis == "pessimistic":
        return t.pessimistic
    if basis == "expected":
        fn = pert_mean if distribution == "pert" else triangular_mean
        return fn(t.optimistic, t.most_likely, t.pessimistic)
    if basis == "most_likely":
        return t.most_likely
    raise ValueError(f"unknown basis {basis!r}")


def cpm(tasks: list[Task], basis: str = "most_likely", distribution: str = "pert") -> CpmResult:
    """Run forward and backward passes."""
    dur = {t.task_id: task_duration(t, basis, distribution) for t in tasks}
    preds = {t.task_id: list(t.predecessors) for t in tasks}
    order = topological_order(preds)
    succ: dict[str, list[str]] = {k: [] for k in preds}
    for k, ps in preds.items():
        for p in ps:
            succ[p].append(k)
    es: dict[str, float] = {}
    ef: dict[str, float] = {}
    for k in order:
        es[k] = max((ef[p] for p in preds[k]), default=0.0)
        ef[k] = es[k] + dur[k]
    total = max(ef.values())
    ls: dict[str, float] = {}
    lf: dict[str, float] = {}
    for k in reversed(order):
        lf[k] = min((ls[s] for s in succ[k]), default=total)
        ls[k] = lf[k] - dur[k]
    rows = {}
    for k in order:
        ff = min((es[s] for s in succ[k]), default=total) - ef[k]
        tf = ls[k] - es[k]
        rows[k] = CpmRow(k, dur[k], es[k], ef[k], ls[k], lf[k], tf, ff, tf <= TOL)
    return CpmResult(rows, order, total)
