"""Command line interface."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Annotated

import typer

from . import __version__
from .config import Config
from .cpm import cpm as run_cpm
from .errors import DataError
from .io import load_risks, load_tasks
from .report import headline, to_json, to_markdown
from .sample_data import generate
from .simulation import simulate
from .workdays import count_working_days, roll_forward, working_day_date

app = typer.Typer(add_completion=False, help="Schedule risk simulation from three-point estimates.")


def _version(value: bool) -> None:
    if value:
        typer.echo(f"riskplan {__version__}")
        raise typer.Exit()


@app.callback()
def main(version: Annotated[bool, typer.Option("--version", callback=_version, is_eager=True)] = False) -> None:
    """Schedule risk simulation from three-point estimates."""


def _fail(msg: str) -> typer.Exit:
    typer.echo(f"Error: {msg}", err=True)
    return typer.Exit(1)


def _date(s: str | None) -> date | None:
    if s is None:
        return None
    try:
        return date.fromisoformat(s.strip())
    except ValueError:
        raise DataError(f"unparsable date: {s!r} (use YYYY-MM-DD)") from None


def _holidays(s: str | None) -> frozenset[date]:
    return frozenset(d for p in (s or "").split(",") if p.strip() and (d := _date(p)))


@app.command()
def validate(tasks_csv: Path, risks: Annotated[Path | None, typer.Option("--risks")] = None) -> None:
    """Validate input files."""
    try:
        tasks, warns = load_tasks(tasks_csv)
        n_risks = len(load_risks(risks, tasks)) if risks else 0
    except (DataError, OSError) as e:
        raise _fail(str(e)) from None
    for w in warns:
        typer.echo(f"Warning: {w}")
    typer.echo(f"OK: {len(tasks)} tasks, {n_risks} risks")


@app.command()
def cpm(
    tasks_csv: Path,
    basis: Annotated[str, typer.Option()] = "most_likely",
    distribution: Annotated[str, typer.Option()] = "pert",
    start_date: Annotated[str | None, typer.Option()] = None,
    holidays: Annotated[str | None, typer.Option()] = None,
    fmt: Annotated[str, typer.Option("--format")] = "md",
    out: Annotated[Path | None, typer.Option("--out")] = None,
) -> None:
    """Deterministic critical path table."""
    try:
        tasks, _ = load_tasks(tasks_csv)
        res = run_cpm(tasks, basis, distribution)
        start = _date(start_date)
        hol = _holidays(holidays)
        if start:
            start = roll_forward(start, hol)
    except (DataError, ValueError, OSError) as e:
        raise _fail(str(e)) from None
    def dt(v: float) -> str:
        return working_day_date(start, v, hol).isoformat() if start else ""
    data = {
        "basis": basis, "project_duration": res.duration, "critical_tasks": res.critical_tasks,
        "finish_date": dt(res.duration) or None,
        "tasks": [{"task_id": k, "es": r.es, "ef": r.ef, "ls": r.ls, "lf": r.lf,
                   "total_float": r.total_float, "free_float": r.free_float, "critical": r.critical,
                   "finish_date": dt(r.ef) or None} for k, r in res.rows.items()],
    }
    if fmt == "json":
        text = json.dumps(data, indent=2, sort_keys=True) + "\n"
    elif fmt == "csv":
        cols = ["task_id", "es", "ef", "ls", "lf", "total_float", "free_float", "critical", "finish_date"]
        text = ",".join(cols) + "\n" + "".join(
            ",".join("" if t[c] is None else str(t[c]) for c in cols) + "\n" for t in data["tasks"])  # type: ignore[attr-defined,union-attr]
    else:
        lines = [f"Project duration: {res.duration:g} working days"
                 + (f" (finish {dt(res.duration)})" if start else ""),
                 f"Critical tasks: {', '.join(res.critical_tasks)}", "",
                 "| Task | ES | EF | LS | LF | Total float | Free float | Critical |" + (" Finish |" if start else ""),
                 "|---|---|---|---|---|---|---|---|" + ("---|" if start else "")]
        for k, r in res.rows.items():
            lines.append(f"| {k} | {r.es:g} | {r.ef:g} | {r.ls:g} | {r.lf:g} | {r.total_float:g} | "
                         f"{r.free_float:g} | {'yes' if r.critical else 'no'} |" + (f" {dt(r.ef)} |" if start else ""))
        text = "\n".join(lines) + "\n"
    if out:
        out.write_text(text, encoding="utf-8")
    else:
        typer.echo(text, nl=False)


@app.command()
def simulate_cmd(
    tasks_csv: Path,
    risks: Annotated[Path | None, typer.Option("--risks")] = None,
    start_date: Annotated[str | None, typer.Option()] = None,
    holidays: Annotated[str | None, typer.Option()] = None,
    iterations: Annotated[int, typer.Option()] = 10000,
    seed: Annotated[int, typer.Option()] = 42,
    distribution: Annotated[str, typer.Option()] = "pert",
    confidence: Annotated[float, typer.Option()] = 0.8,
    deadline_days: Annotated[int | None, typer.Option()] = None,
    deadline_date: Annotated[str | None, typer.Option()] = None,
    budget: Annotated[float | None, typer.Option()] = None,
    overhead_per_day: Annotated[float, typer.Option()] = 0.0,
    fmt: Annotated[str, typer.Option("--format")] = "md",
    out: Annotated[Path | None, typer.Option("--out")] = None,
) -> None:
    """Run the Monte Carlo simulation."""
    if deadline_days is not None and deadline_date is not None:
        typer.echo("Usage error: give --deadline-days or --deadline-date, not both", err=True)
        raise typer.Exit(2)
    if deadline_date is not None and start_date is None:
        typer.echo("Usage error: --deadline-date requires --start-date", err=True)
        raise typer.Exit(2)
    try:
        tasks, warns = load_tasks(tasks_csv)
        rks = load_risks(risks, tasks) if risks else []
        start = _date(start_date)
        hol = _holidays(holidays)
        if start:
            rolled = roll_forward(start, hol)
            if rolled != start:
                warns.append(f"start date {start} is not a working day; rolled to {rolled}")
            start = rolled
        dl = deadline_days
        if deadline_date is not None and start:
            dd = _date(deadline_date)
            assert dd is not None
            if dd < start:
                raise DataError("deadline date is before the start date")
            dl = count_working_days(start, dd, hol)
        cfg = Config(start, hol, iterations, seed, distribution, confidence, dl, budget, overhead_per_day)
        res = simulate(tasks, rks, cfg, warns)
    except (DataError, OSError) as e:
        raise _fail(str(e)) from None
    text = to_json(res) if fmt == "json" else to_markdown(res)
    if out:
        out.write_text(text, encoding="utf-8")
    typer.echo(headline(res))
    typer.echo("")
    typer.echo(text if not out else f"Report written to {out}", nl=False)


app.registered_commands[-1].name = "simulate"


@app.command()
def sample(
    out: Annotated[Path, typer.Option("--out")],
    tasks: Annotated[int, typer.Option("--tasks")] = 40,
    seed: Annotated[int, typer.Option("--seed")] = 42,
) -> None:
    """Write a synthetic tasks.csv and risks.csv."""
    out.mkdir(parents=True, exist_ok=True)
    t, r = generate(tasks, seed)
    (out / "tasks.csv").write_text(t, encoding="utf-8", newline="")
    (out / "risks.csv").write_text(r, encoding="utf-8", newline="")
    typer.echo(f"Wrote {out / 'tasks.csv'} and {out / 'risks.csv'}")
