"""Data models."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    """A project task with a three-point estimate in working days."""

    task_id: str
    name: str
    predecessors: tuple[str, ...]
    optimistic: float
    most_likely: float
    pessimistic: float
    cost_fixed: float = 0.0
    cost_per_day: float = 0.0


@dataclass(frozen=True)
class Risk:
    """A discrete, independent risk event attached to a task."""

    risk_id: str
    task_id: str
    probability: float
    impact_days: float
    description: str = ""
