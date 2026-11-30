"""Markdown and JSON reports."""
from __future__ import annotations

import json

from .simulation import SimulationResult
from .workdays import working_day_date


def _d(res: SimulationResult, days: float) -> str:
    s = res.config.start_date
    return f" ({working_day_date(s, days, res.config.holidays).isoformat()})" if s else ""


def headline(res: SimulationResult) -> str:
    """Plain-English summary sentence."""
    cfg = res.config
    plan = res.cpm.duration
    p_plan = res.deadline_probability(plan)
    conf = percentile_days(res)
    cont, _ = res.contingency()
    return (f"The most-likely plan finishes in {plan:g} working days{_d(res, plan)}. "
            f"The chance of finishing by then is {p_plan:.1%}. "
            f"For {cfg.confidence:.0%} confidence plan for {conf:.1f} working days{_d(res, conf)}, "
            f"which is {cont:.1f} days of contingency.")


def percentile_days(res: SimulationResult) -> float:
    """Duration at the planning confidence."""
    from .simulation import percentile
    return percentile(res.durations, res.config.confidence * 100)


def to_dict(res: SimulationResult) -> dict[str, object]:
    """Stable, rounded machine-readable summary."""
    cfg = res.config
    r4 = lambda x: None if x is None else round(float(x), 4)  # noqa: E731
    r6 = lambda x: None if x is None else round(float(x), 6)  # noqa: E731
    out: dict[str, object] = {
        "iterations": cfg.iterations, "seed": cfg.seed, "distribution": cfg.distribution,
        "start_date": cfg.start_date.isoformat() if cfg.start_date else None,
        "cpm_duration": r4(res.cpm.duration), "critical_path": res.cpm.critical_tasks,
        "mean": r4(res.durations.mean()), "sd": r4(res.durations.std(ddof=1)),
        "min": r4(res.durations.min()), "max": r4(res.durations.max()),
        "percentiles": {k: r4(v) for k, v in res.percentiles().items()},
        "probability_of_cpm_duration": r6(res.deadline_probability(res.cpm.duration)),
        "contingency_days": r4(res.contingency()[0]),
        "tasks": [{"task_id": t.task_id, "mean": r4(t.mean), "sd": r4(t.sd),
                   "criticality": r6(t.criticality), "correlation": r6(t.correlation),
                   "ssi": r6(t.ssi)} for t in res.task_stats],
        "risks": [{k: (r6(v) if isinstance(v, float) else v) for k, v in r.items()}
                  for r in res.risk_stats],
        "warnings": res.warnings,
    }
    if cfg.deadline_days is not None:
        out["deadline_days"] = cfg.deadline_days
        out["deadline_probability"] = r6(res.deadline_probability(cfg.deadline_days))
    if res.costs is not None:
        import numpy as np
        out["cost_mean"] = r4(res.costs.mean())
        out["cost_percentiles"] = {f"P{p}": r4(np.quantile(res.costs, p / 100)) for p in (10, 50, 80, 90)}
        if cfg.budget is not None:
            out["budget_probability"] = r6(float(np.mean(res.costs <= cfg.budget + 1e-9)))
            if cfg.deadline_days is not None:
                out["joint_probability"] = r6(res.joint_probability(cfg.deadline_days, cfg.budget))
    return out


def to_json(res: SimulationResult) -> str:
    """Deterministic JSON report."""
    return json.dumps(to_dict(res), indent=2, sort_keys=True) + "\n"


def to_markdown(res: SimulationResult, top: int = 10) -> str:
    """Markdown report."""
    cfg = res.config
    L = ["# Schedule risk report", "",
         f"Iterations: {cfg.iterations}, seed: {cfg.seed}, distribution: {cfg.distribution}, "
         f"start date: {cfg.start_date or 'none'}", "", headline(res), "",
         "## Percentiles", "", "| Percentile | Working days | Date |", "|---|---|---|"]
    for k, v in res.percentiles().items():
        dt = working_day_date(cfg.start_date, v, cfg.holidays).isoformat() if cfg.start_date else "-"
        L.append(f"| {k} | {v:.2f} | {dt} |")
    if cfg.deadline_days is not None:
        L += ["", f"Probability of finishing within {cfg.deadline_days} working days: "
              f"{res.deadline_probability(cfg.deadline_days):.1%}"]
    d = to_dict(res)
    if "cost_mean" in d:
        L += ["", f"Expected cost: {d['cost_mean']}"]
        if "budget_probability" in d:
            L.append(f"Probability of staying within budget: {float(d['budget_probability']):.1%}")  # type: ignore[arg-type]
    L += ["", f"Critical path (most-likely plan): {' -> '.join(res.cpm.critical_tasks)}", "",
          f"## Top {top} tasks by criticality", "",
          "| Task | Criticality | Mean days | SD | Correlation | SSI |", "|---|---|---|---|---|---|"]
    f = lambda x: "-" if x is None else f"{x:.3f}"  # noqa: E731
    for t in sorted(res.task_stats, key=lambda t: (-t.criticality, t.task_id))[:top]:
        L.append(f"| {t.task_id} | {t.criticality:.3f} | {t.mean:.2f} | {t.sd:.2f} | {f(t.correlation)} | {f(t.ssi)} |")
    if res.risk_stats:
        L += ["", "## Risk register", "", "| Risk | Task | Probability | Impact | Expected days |", "|---|---|---|---|---|"]
        for r in res.risk_stats:
            L.append(f"| {r['risk_id']} | {r['task_id']} | {r['probability']} | {r['impact_days']} | {float(r['expected_days']):.2f} |")  # type: ignore[arg-type]
    p1, p2, ok = res.convergence()
    L += ["", f"Convergence: P80 first half {p1:.2f}, second half {p2:.2f} ({'ok' if ok else 'not converged'})"]
    if res.warnings:
        L += ["", "## Warnings", ""] + [f"- {w}" for w in res.warnings]
    L += ["", "## Assumptions and limitations", "",
          "Estimates are subjective; task durations and risks are sampled independently; "
          "finish-to-start dependencies only; one Monday to Friday calendar; no resource limits. "
          "The output is a decision aid, not a guarantee.", ""]
    return "\n".join(L)
