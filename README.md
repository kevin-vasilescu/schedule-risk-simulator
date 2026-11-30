# schedule-risk-simulator

Turn a task list with three-point estimates into the probability of hitting your deadline: critical path, Monte Carlo schedule and cost risk, criticality, and sensitivity in one command (`riskplan`).

Status: v0.1.0, partial implementation of the original spec (see docs/decisions.md). Verified by running pytest on Python 3.12 (18 tests passing) before upload. ruff and mypy have not been run.

## Install

```
pip install git+https://github.com/kevin-vasilescu/schedule-risk-simulator.git
```

## Quickstart

```
riskplan sample --out ./tmp
riskplan validate ./tmp/tasks.csv --risks ./tmp/risks.csv
riskplan cpm ./tmp/tasks.csv --start-date 2025-03-03
riskplan simulate ./tmp/tasks.csv --risks ./tmp/risks.csv --start-date 2025-03-03
```

Real output of `riskplan simulate` on the generated sample (seed 42, 10,000 iterations): the most-likely plan finishes in 48 working days (2025-05-07), the chance of finishing by then is 0.4%, and the 80% confidence duration is 66.5 working days (2025-06-03).

Real output of `riskplan cpm tests/fixtures/network.csv --start-date 2025-03-03`: project duration 13 working days, finish 2025-03-19, critical tasks A, B, D, F.

On `tests/fixtures/parallel.csv` (triangular, 200,000 iterations, deadline 12): mean 10.6646, P80 11.4668, deadline probability 0.875405. The hand-calculated values are 10.6667, 11.4702 and 0.875.

## Input

tasks.csv columns: task_id, name, predecessors (separated by ";"), optimistic, most_likely, pessimistic, cost_fixed, cost_per_day. risks.csv columns: risk_id, task_id, probability, impact_days, description. Files may be UTF-8 with a BOM and CRLF line endings.

## Commands

| Command | Purpose |
|---|---|
| `riskplan simulate TASKS_CSV` | Monte Carlo summary, `--format md` or `json`, `--out PATH` |
| `riskplan cpm TASKS_CSV` | Deterministic critical path, `--format md`, `json` or `csv` |
| `riskplan validate TASKS_CSV` | Validate inputs |
| `riskplan sample --out DIR` | Write fake sample CSVs |

## Limitations

Results are only as good as the subjective estimates. Tasks and risks are sampled independently, dependencies are finish-to-start with zero lag, there is one Monday to Friday calendar, and there is no resource modelling. Not yet implemented: what-if scenarios, HTML and XLSX reports, Hypothesis and golden tests, benchmarks, CodeQL. Do not commit real project exports to a public repo.

## Development

```
pip install -e ".[dev]"
pytest
```

MIT licensed.
