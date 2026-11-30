"""Chunked, vectorised Monte Carlo schedule and cost simulation."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from .config import Config
from .cpm import TOL, CpmResult, cpm
from .distributions import sample_durations
from .graph import topological_order
from .models import Risk, Task

CHUNK = 10_000
PCTS = (10, 50, 80, 90)


def percentile(values: NDArray[np.float64], p: float) -> float:
    """Percentile p (0-100) with linear interpolation."""
    return float(np.quantile(values, p / 100, method="linear"))


def deadline_probability(values: NDArray[np.float64], deadline: float) -> float:
    """P(value <= deadline)."""
    return float(np.mean(values <= deadline + 1e-9))


def joint_probability(
    durations: NDArray[np.float64], costs: NDArray[np.float64], deadline: float, budget: float
) -> float:
    """P(duration <= deadline and cost <= budget)."""
    return float(np.mean((durations <= deadline + 1e-9) & (costs <= budget + 1e-9)))


def streaming_correlation(n: int, sx: float, sy: float, sxy: float, sx2: float, sy2: float) -> float | None:
    """Pearson r from accumulated sums; None if either variance is 0."""
    vx = n * sx2 - sx * sx
    vy = n * sy2 - sy * sy
    if vx <= 1e-12 or vy <= 1e-12:
        return None
    return (n * sxy - sx * sy) / math.sqrt(vx * vy)


@dataclass
class TaskStats:
    """Per-task simulation statistics."""

    task_id: str
    mean: float
    sd: float
    criticality: float
    correlation: float | None
    ssi: float | None


@dataclass
class SimulationResult:
    """Output of simulate()."""

    config: Config
    durations: NDArray[np.float64]
    costs: NDArray[np.float64] | None
    cpm: CpmResult
    task_stats: list[TaskStats]
    risk_stats: list[dict[str, float | str]]
    warnings: list[str] = field(default_factory=list)

    def percentiles(self) -> dict[str, float]:
        """Duration percentiles including the planning confidence."""
        out = {f"P{p}": percentile(self.durations, p) for p in PCTS}
        out[f"P{round(self.config.confidence * 100)}"] = percentile(
            self.durations, self.config.confidence * 100)
        return dict(sorted(out.items(), key=lambda kv: kv[1]))

    def deadline_probability(self, days: float) -> float:
        """P(project duration <= days)."""
        return deadline_probability(self.durations, days)

    def joint_probability(self, days: float, budget: float) -> float | None:
        """P(duration <= days and cost <= budget); None without cost data."""
        if self.costs is None:
            return None
        return joint_probability(self.durations, self.costs, days, budget)

    def convergence(self) -> tuple[float, float, bool]:
        """P80 of each half and whether they agree within tolerance."""
        h = len(self.durations) // 2
        p1, p2 = percentile(self.durations[:h], 80), percentile(self.durations[h:], 80)
        tol = max(0.5, 0.01 * percentile(self.durations, 80))
        return p1, p2, abs(p1 - p2) <= tol

    def contingency(self) -> tuple[float, float | None]:
        """Planning-confidence percentile minus CPM duration, in days and percent."""
        c = percentile(self.durations, self.config.confidence * 100) - self.cpm.duration
        return c, (100 * c / self.cpm.duration if self.cpm.duration > 0 else None)


def simulate(tasks: list[Task], risks: list[Risk] | None = None, config: Config | None = None,
             warnings: list[str] | None = None) -> SimulationResult:
    """Run the Monte Carlo simulation.

    Tasks are sorted by id and risks by risk_id, so results do not depend on row order.
    Task i uses random stream i and risk j uses stream n_tasks + j.
    """
    cfg = config or Config()
    risks = sorted(risks or [], key=lambda r: r.risk_id)
    ts = sorted(tasks, key=lambda t: t.task_id)
    n, nr, iters = len(ts), len(risks), cfg.iterations
    idx = {t.task_id: i for i, t in enumerate(ts)}
    preds = [[idx[p] for p in t.predecessors] for t in ts]
    order = [idx[k] for k in topological_order({t.task_id: list(t.predecessors) for t in ts})]
    succ: list[list[int]] = [[] for _ in range(n)]
    for i, ps in enumerate(preds):
        for p in ps:
            succ[p].append(i)
    streams = np.random.SeedSequence(cfg.seed).spawn(n + nr)
    gens = [np.random.default_rng(s) for s in streams]
    risks_by_task: dict[int, list[tuple[int, Risk]]] = {}
    for j, r in enumerate(risks):
        risks_by_task.setdefault(idx[r.task_id], []).append((j, r))
    has_cost = any(t.cost_fixed or t.cost_per_day for t in ts) or cfg.overhead_per_day > 0
    cfix = np.array([t.cost_fixed for t in ts])
    cday = np.array([t.cost_per_day for t in ts])

    proj = np.empty(iters)
    cost = np.empty(iters)
    s_d, s_d2, crit = np.zeros(n), np.zeros(n), np.zeros(n)
    sxy, sx = np.zeros(n), np.zeros(n)
    sy = sy2 = 0.0
    occur = np.zeros(nr)
    for lo in range(0, iters, CHUNK):
        k = min(CHUNK, iters - lo)
        d = np.empty((n, k))
        for i, t in enumerate(ts):
            d[i] = sample_durations(gens[i], t.optimistic, t.most_likely, t.pessimistic, k, cfg.distribution)
        for j, r in enumerate(risks):
            hit = gens[n + j].random(k) < r.probability
            occur[j] += hit.sum()
            d[idx[r.task_id]] += hit * r.impact_days
        es = np.zeros((n, k))
        ef = np.empty((n, k))
        for i in order:
            if preds[i]:
                es[i] = np.max([ef[p] for p in preds[i]], axis=0)
            ef[i] = es[i] + d[i]
        total = ef.max(axis=0)
        lf = np.empty((n, k))
        for i in reversed(order):
            lf[i] = np.min([lf[s] - d[s] for s in succ[i]], axis=0) if succ[i] else total
        crit += ((lf - d - es) <= TOL).sum(axis=1)
        proj[lo:lo + k] = total
        cost[lo:lo + k] = (cfix[:, None] + cday[:, None] * d).sum(axis=0) + cfg.overhead_per_day * total
        s_d += d.sum(axis=1)
        s_d2 += (d * d).sum(axis=1)
        sx += d.sum(axis=1)
        sxy += d @ total
        sy += total.sum()
        sy2 += float(total @ total)

    sd_proj = float(np.std(proj, ddof=1))
    stats: list[TaskStats] = []
    for i, t in enumerate(ts):
        mean = s_d[i] / iters
        sd = math.sqrt(max(0.0, (s_d2[i] - iters * mean * mean) / (iters - 1)))
        r_ = streaming_correlation(iters, sx[i], sy, sxy[i], s_d2[i], sy2)
        c = crit[i] / iters
        ssi = None if sd_proj == 0 else (0.0 if sd == 0 else c * sd / sd_proj)
        stats.append(TaskStats(t.task_id, float(mean), sd, float(c), r_, ssi))
    rstats: list[dict[str, float | str]] = [
        {"risk_id": r.risk_id, "task_id": r.task_id, "probability": r.probability,
         "impact_days": r.impact_days, "expected_days": r.probability * r.impact_days,
         "task_criticality": stats[idx[r.task_id]].criticality,
         "observed_frequency": float(occur[j] / iters)}
        for j, r in enumerate(risks)]
    warns = list(warnings or [])
    if iters < 1000:
        warns.append("fewer than 1000 iterations; results are noisy")
    if not risks:
        warns.append("no risks given")
    res = SimulationResult(cfg, proj, cost if has_cost else None, cpm(ts), stats, rstats, warns)
    if not res.convergence()[2]:
        warns.append("convergence not reached: P80 differs between halves; raise --iterations")
    return res
