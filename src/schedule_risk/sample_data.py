"""Deterministic synthetic sample project (fictional product launch)."""
from __future__ import annotations

import numpy as np

PHASES = ["Discovery", "Design", "Build", "Test", "Launch"]


def generate(n_tasks: int = 40, seed: int = 42) -> tuple[str, str]:
    """Return (tasks.csv, risks.csv) text for a fake project."""
    rng = np.random.default_rng(seed)
    per = max(2, n_tasks // len(PHASES))
    rows: list[str] = ["task_id,name,predecessors,optimistic,most_likely,pessimistic,cost_fixed,cost_per_day"]
    prev: list[str] = []
    ids: list[str] = []
    count = 0
    for ph, phase in enumerate(PHASES):
        cur: list[str] = []
        size = per if ph < len(PHASES) - 1 else n_tasks - count
        for k in range(max(size, 1)):
            count += 1
            tid = f"T{count:03d}"
            ml = float(rng.integers(3, 12))
            skew = 2.6 if k % 2 == 0 else 1.3
            opt = max(1.0, round(ml * 0.7))
            pes = round(ml * skew)
            pre = list(prev)
            if prev and k % 3 == 0 and len(prev) > 1:
                pre = [prev[k % len(prev)], prev[(k + 1) % len(prev)]]
            elif prev:
                pre = [prev[k % len(prev)]]
            rows.append(f"{tid},{phase} item {k + 1} (fake),{';'.join(pre)},{opt:g},{ml:g},{pes:g},"
                        f"{int(rng.integers(0, 3)) * 500},{int(rng.integers(2, 6)) * 100}")
            cur.append(tid)
            ids.append(tid)
        prev = cur
    risks = ["risk_id,task_id,probability,impact_days,description"]
    picks = rng.choice(len(ids), size=min(8, len(ids)), replace=False)
    for j, p in enumerate(sorted(picks), start=1):
        risks.append(f"R{j:02d},{ids[p]},{round(float(rng.uniform(0.1, 0.5)), 2)},"
                     f"{int(rng.integers(3, 10))},Fake risk event {j}")
    return "\n".join(rows) + "\n", "\n".join(risks) + "\n"
