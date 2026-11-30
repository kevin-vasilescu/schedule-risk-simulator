"""Three-point distributions."""
from __future__ import annotations

import numpy as np
from numpy.typing import NDArray


def pert_mean(a: float, m: float, b: float) -> float:
    """Beta-PERT mean (a + 4m + b) / 6."""
    return (a + 4 * m + b) / 6


def pert_variance(a: float, m: float, b: float) -> float:
    """Exact Beta-PERT (lambda=4) variance (mean - a)(b - mean) / 7."""
    mean = pert_mean(a, m, b)
    return (mean - a) * (b - mean) / 7


def triangular_mean(a: float, m: float, b: float) -> float:
    """Triangular mean (a + m + b) / 3."""
    return (a + m + b) / 3


def triangular_variance(a: float, m: float, b: float) -> float:
    """Triangular variance (a^2+m^2+b^2-am-ab-mb) / 18."""
    return (a * a + m * m + b * b - a * m - a * b - m * b) / 18


def sample_durations(
    rng: np.random.Generator, a: float, m: float, b: float, n: int, distribution: str
) -> NDArray[np.float64]:
    """Draw n durations; constant (no draws) when a == b."""
    if a == b:
        return np.full(n, float(a))
    if distribution == "triangular":
        return rng.triangular(a, m, b, n)
    p = (m - a) / (b - a)
    return a + (b - a) * rng.beta(1 + 4 * p, 1 + 4 * (1 - p), n)
