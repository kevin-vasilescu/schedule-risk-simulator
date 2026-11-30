<h1 align="center">schedule-risk-simulator</h1>

<p align="center">
  <b>How likely are you to finish on time?</b><br>
  Turn a task list with three-point estimates into the probability of hitting your deadline.
</p>

<p align="center">
  <a href="https://github.com/kevin-vasilescu/schedule-risk-simulator/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/kevin-vasilescu/schedule-risk-simulator/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-blue">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green">
  <img alt="Version 0.1.0" src="https://img.shields.io/badge/version-0.1.0-orange">
</p>

---

A plan with a single finish date is almost always optimistic. When several paths run in parallel, the project ends when the **slowest** one ends, so the expected finish is later than the plan says. `riskplan` shows you by how much, using Monte Carlo simulation on a plain CSV export from your spreadsheet.

## Example

On the generated sample project (40 fake tasks, 8 risk events, seed 42, 10,000 iterations):

> The most-likely plan finishes in **48 working days** (2025-05-07). The chance of finishing by then is **0.4%**. For 80% confidence plan for **66.5 working days** (2025-06-03), which is **18.5 days** of contingency.

| Percentile | Working days | Date |
|---|---|---|
| P10 | 53.62 | 2025-05-15 |
| P50 | 60.71 | 2025-05-26 |
| P80 | 66.45 | 2025-06-03 |
| P90 | 69.77 | 2025-06-06 |

These numbers come from running the tool, not from hand editing.

## Features

| Area | What you get |
|---|---|
| Critical path | Early and late dates, total and free float, critical flags |
| Estimates | Beta-PERT (default) or triangular, from optimistic, most likely and pessimistic values |
| Calendar | Monday to Friday plus your holidays, with real dates from a start date |
| Risk events | Independent events with a probability and a day impact |
| Cost | Per-task fixed and daily cost, project overhead, budget probability |
| Sensitivity | Criticality index, correlation and schedule sensitivity index per task |
| Reports | Markdown and JSON, byte-identical for the same input and seed |
| Reliability | Seeded random streams, so results do not depend on row order |

## Install

```bash
pip install git+https://github.com/kevin-vasilescu/schedule-risk-simulator.git
```

Requires Python 3.11 or newer. Runtime dependencies: numpy and typer.

## Quickstart

```bash
riskplan sample --out ./demo
riskplan validate ./demo/tasks.csv --risks ./demo/risks.csv
riskplan cpm ./demo/tasks.csv --start-date 2025-03-03
riskplan simulate ./demo/tasks.csv --risks ./demo/risks.csv --start-date 2025-03-03 --out report.md
```

Critical path output for the small network in `tests/fixtures/network.csv`:

```text
Project duration: 13 working days (finish 2025-03-19)
Critical tasks: A, B, D, F

| Task | ES | EF | LS | LF | Total float | Free float | Critical | Finish |
|---|---|---|---|---|---|---|---|---|
| A | 0 | 3 | 0 | 3 | 0 | 0 | yes | 2025-03-05 |
| B | 3 | 7 | 3 | 7 | 0 | 0 | yes | 2025-03-11 |
| C | 3 | 5 | 5 | 7 | 2 | 0 | no | 2025-03-07 |
| D | 7 | 12 | 7 | 12 | 0 | 0 | yes | 2025-03-18 |
| E | 5 | 7 | 10 | 12 | 5 | 5 | no | 2025-03-11 |
| F | 12 | 13 | 12 | 13 | 0 | 0 | yes | 2025-03-19 |
```

## Why the plan date is optimistic

Two parallel tasks: X takes exactly 10 days, Y is triangular with estimates 6, 10 and 14. Each looks like a 10-day task, so the plan says 10 days.

| | Plan | Simulation (200,000 runs) | Exact value |
|---|---|---|---|
| Mean duration | 10 | 10.6646 | 10.6667 |
| P80 | 10 | 11.4668 | 11.4702 |
| Chance of finishing within 12 days | | 87.5% | 87.5% |

The exact values are worked out by hand in the test suite, and the tests check the simulation against them.

## Commands

| Command | What it does |
|---|---|
| `riskplan simulate TASKS_CSV` | Monte Carlo summary. Options: `--risks`, `--start-date`, `--holidays`, `--iterations`, `--seed`, `--distribution`, `--confidence`, `--deadline-days`, `--deadline-date`, `--budget`, `--overhead-per-day`, `--format md` or `json`, `--out` |
| `riskplan cpm TASKS_CSV` | Deterministic critical path. Options: `--basis`, `--distribution`, `--start-date`, `--holidays`, `--format md`, `json` or `csv`, `--out` |
| `riskplan validate TASKS_CSV` | Check the input files and report problems with row numbers |
| `riskplan sample --out DIR` | Write a fake product-launch project to try the tool |

Exit codes: 0 success, 1 data error, 2 usage error.

## Input files

**tasks.csv**

| Column | Required | Meaning |
|---|---|---|
| task_id | yes | Unique id |
| name | no | Label |
| predecessors | no | Ids separated by `;` |
| optimistic, most_likely, pessimistic | yes | Working days, with optimistic <= most_likely <= pessimistic |
| cost_fixed, cost_per_day | no | Costs, default 0 |

**risks.csv**: `risk_id`, `task_id`, `probability` (0 to 1), `impact_days`, `description`.

Files can be UTF-8 with a byte-order mark and CRLF line endings, as exported by Excel.

## Python API

```python
from schedule_risk import Config, load_risks, load_tasks, simulate

tasks, warnings = load_tasks("tasks.csv")
risks = load_risks("risks.csv", tasks)
result = simulate(tasks, risks, Config(iterations=20000, deadline_days=60))

print(result.percentiles())
print(result.deadline_probability(60))
```

## Limitations

- Results are only as good as the three-point estimates, which are subjective.
- Tasks and risk events are sampled independently, which understates the spread when tasks share a common cause.
- Dependencies are finish-to-start with zero lag. There is one working calendar and no resource limits.
- Not implemented yet: what-if scenarios, HTML and XLSX reports, property-based and golden tests, benchmarks, CodeQL.
- The output is a decision aid, not a guarantee.

## Confidentiality

Project plans and costs are sensitive. Do not commit real project exports to a public repository. The sample data uses obviously fake names.

## Development

```bash
pip install -e ".[dev]"
pytest
```

See [docs/decisions.md](docs/decisions.md) for design decisions and verification status.

## License

MIT, see [LICENSE](LICENSE).
