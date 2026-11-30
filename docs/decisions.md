# Decisions

## Scope: P0 only
Context: the build prompt defines P0, P1 and P2 tiers. Decision: this release ships a subset of P0 and nothing from P1/P2 (no what-if, HTML report, XLSX, Hypothesis tests, CodeQL, benchmarks). Consequence: see the README limitations section.

## No pandas or jinja2
Context: the prompt lists pandas and jinja2 as runtime dependencies. Decision: CSV is read with the standard library and reports are plain strings, so only numpy and typer are required. Consequence: smaller install.

## PERT variance
Decision: the exact Beta-PERT variance is (mean - a)(b - mean) / 7, not ((b - a) / 6)^2. Tests use the exact value.

## Verification status
Tests were run in a Linux sandbox with Python 3.12 only. ruff and mypy were not available there, so lint and type checks have not been run, and CI had not been run on GitHub at the time of the first upload.
