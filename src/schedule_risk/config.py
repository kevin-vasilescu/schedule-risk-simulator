"""Simulation configuration."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .errors import DataError


@dataclass(frozen=True)
class Config:
    """Simulation options. See docs/usage.md."""

    start_date: date | None = None
    holidays: frozenset[date] = frozenset()
    iterations: int = 10000
    seed: int = 42
    distribution: str = "pert"
    confidence: float = 0.80
    deadline_days: int | None = None
    budget: float | None = None
    overhead_per_day: float = 0.0

    def __post_init__(self) -> None:
        if not 100 <= self.iterations <= 5_000_000:
            raise DataError("iterations must be between 100 and 5000000")
        if self.distribution not in ("pert", "triangular"):
            raise DataError("distribution must be 'pert' or 'triangular'")
        if not 0 < self.confidence < 1:
            raise DataError("confidence must be strictly between 0 and 1")
        if self.deadline_days is not None and self.deadline_days < 0:
            raise DataError("deadline_days must be >= 0")
        if self.budget is not None and self.budget <= 0:
            raise DataError("budget must be > 0")
        if self.overhead_per_day < 0:
            raise DataError("overhead_per_day must be >= 0")
