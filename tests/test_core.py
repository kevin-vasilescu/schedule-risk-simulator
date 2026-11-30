"""Tests built from hand-calculated worked examples (docs/formulas.md)."""
from datetime import date

import numpy as np
import pytest
from typer.testing import CliRunner

from schedule_risk import (Config, cpm, load_risks, load_tasks, pert_mean, pert_variance, simulate,
                           triangular_mean, triangular_variance, working_day_date)
from schedule_risk.cli import app
from schedule_risk.errors import DataError
from schedule_risk.graph import find_cycle, topological_order
from schedule_risk.simulation import percentile, streaming_correlation, deadline_probability
from schedule_risk.workdays import count_working_days

N = 200_000
MON = date(2025, 3, 3)


def test_example1_moments():
    assert pert_mean(2, 5, 14) == pytest.approx(6.0, abs=1e-9)
    assert pert_variance(2, 5, 14) == pytest.approx(32 / 7, abs=1e-9)
    assert triangular_mean(2, 5, 14) == pytest.approx(7.0, abs=1e-9)
    assert triangular_variance(2, 5, 14) == pytest.approx(117 / 18, abs=1e-9)


def test_example2_cpm(fix):
    tasks, _ = load_tasks(fix / "network.csv")
    r = cpm(tasks)
    assert r.duration == 13
    assert r.critical_tasks == ["A", "B", "D", "F"]
    tf = {k: v.total_float for k, v in r.rows.items()}
    ff = {k: v.free_float for k, v in r.rows.items()}
    assert tf == {"A": 0, "B": 0, "C": 2, "D": 0, "E": 5, "F": 0}
    assert ff == {"A": 0, "B": 0, "C": 0, "D": 0, "E": 5, "F": 0}
    assert (r.rows["D"].es, r.rows["D"].ef, r.rows["E"].ls) == (7, 12, 10)


def test_example2_simulation_is_deterministic(fix):
    tasks, _ = load_tasks(fix / "network.csv")
    res = simulate(tasks, None, Config(iterations=1000))
    assert set(res.durations) == {13.0}
    crit = {t.task_id: t.criticality for t in res.task_stats}
    assert crit == {"A": 1.0, "B": 1.0, "C": 0.0, "D": 1.0, "E": 0.0, "F": 1.0}
    assert all(t.correlation is None and t.ssi is None for t in res.task_stats)


def test_example3_calendar():
    assert working_day_date(MON, 13) == date(2025, 3, 19)
    assert working_day_date(MON, 12.2) == date(2025, 3, 19)
    assert working_day_date(MON, 13.0000000001) == date(2025, 3, 19)
    assert working_day_date(MON, 0) == MON
    assert working_day_date(MON, 5) == date(2025, 3, 7)
    assert working_day_date(MON, 6) == date(2025, 3, 10)
    assert working_day_date(MON, 13, frozenset({date(2025, 3, 12)})) == date(2025, 3, 20)
    assert count_working_days(MON, date(2025, 3, 19)) == 13
    assert count_working_days(MON, date(2025, 3, 8)) == 5


def test_example4_percentile_and_deadline():
    v = np.arange(1.0, 11.0)
    assert [percentile(v, p) for p in (10, 50, 80, 90)] == pytest.approx([1.9, 5.5, 8.2, 9.1])
    d = np.array([8, 9, 10, 10, 12.0])
    assert deadline_probability(d, 10) == 0.8
    assert deadline_probability(d, 9.5) == 0.4


def test_example5_streaming_correlation():
    x, y = [1, 2, 3, 4], [2, 4, 5, 9]
    sums = np.zeros(5)
    for lo in (0, 2):
        xs, ys = np.array(x[lo:lo + 2]), np.array(y[lo:lo + 2])
        sums += [xs.sum(), ys.sum(), (xs * ys).sum(), (xs * xs).sum(), (ys * ys).sum()]
    assert streaming_correlation(4, *sums) == pytest.approx(11 / np.sqrt(130), abs=1e-4)


def test_example6_chain(fix):
    tasks, _ = load_tasks(fix / "chain.csv")
    res = simulate(tasks, None, Config(iterations=N))
    assert res.durations.mean() == pytest.approx(18.0, abs=0.05)
    assert res.durations.std(ddof=1) == pytest.approx(np.sqrt(96 / 7), abs=0.05)
    for t in res.task_stats:
        assert t.criticality == 1.0
        assert t.correlation == pytest.approx(1 / np.sqrt(3), abs=0.01)
        assert t.ssi == pytest.approx(1 / np.sqrt(3), abs=0.01)


def test_example7_parallel_triangular(fix):
    tasks, _ = load_tasks(fix / "parallel.csv")
    res = simulate(tasks, None, Config(iterations=N, distribution="triangular"))
    assert res.durations.mean() == pytest.approx(32 / 3, abs=0.03)
    p = res.percentiles()
    assert p["P80"] == pytest.approx(14 - np.sqrt(6.4), abs=0.03)
    assert p["P90"] == pytest.approx(14 - np.sqrt(3.2), abs=0.03)
    assert res.deadline_probability(12) == pytest.approx(0.875, abs=0.01)
    assert res.deadline_probability(10) == pytest.approx(0.5, abs=0.01)
    assert res.deadline_probability(9) == 0.0
    crit = {t.task_id: t.criticality for t in res.task_stats}
    assert crit["X"] == pytest.approx(0.5, abs=0.01) and crit["Y"] == pytest.approx(0.5, abs=0.01)


def _risk(fix, **kw):
    tasks, _ = load_tasks(fix / "single_risk.csv")
    risks = load_risks(fix / "single_risk_risks.csv", tasks)
    return simulate(tasks, risks, Config(iterations=N, **kw))


def test_example8_risk(fix):
    res = _risk(fix)
    assert res.durations.mean() == pytest.approx(11.5, abs=0.03)
    assert res.durations.std(ddof=1) == pytest.approx(np.sqrt(5.25), abs=0.05)
    p = res.percentiles()
    assert (p["P50"], p["P80"], p["P90"]) == (10.0, 15.0, 15.0)
    assert res.deadline_probability(12) == pytest.approx(0.7, abs=0.01)
    assert res.deadline_probability(15) == 1.0
    assert res.deadline_probability(9) == 0.0
    assert res.risk_stats[0]["expected_days"] == pytest.approx(1.5)
    assert res.risk_stats[0]["task_criticality"] == 1.0


def test_example9_cost(fix):
    res = _risk(fix)
    assert res.costs is not None and res.costs.mean() == pytest.approx(1150, abs=3.0)
    assert float(np.mean(res.costs <= 1200)) == pytest.approx(0.7, abs=0.01)
    assert res.joint_probability(15, 1200) == pytest.approx(0.7, abs=0.01)
    assert res.joint_probability(12, 1600) == pytest.approx(0.7, abs=0.01)
    assert res.joint_probability(15, 1600) == 1.0
    assert res.joint_probability(15, 999) == 0.0
    res2 = _risk(fix, overhead_per_day=50)
    assert res2.costs is not None and res2.costs.mean() == pytest.approx(1725, abs=4.0)


def test_row_order_and_seed_independence(fix):
    tasks, _ = load_tasks(fix / "chain.csv")
    a = simulate(tasks, None, Config(iterations=1000))
    b = simulate(tasks[::-1], None, Config(iterations=1000))
    c = simulate(tasks, None, Config(iterations=1000, seed=7))
    assert np.array_equal(a.durations, b.durations)
    assert not np.array_equal(a.durations, c.durations)


def test_graph_cycle_and_order():
    assert find_cycle({"A": ["C"], "B": ["A"], "C": ["B"]}) is not None
    assert find_cycle({"A": [], "B": ["A"]}) is None
    assert topological_order({"B": ["A"], "A": [], "C": []}) == ["A", "B", "C"]


def test_long_chain_has_no_recursion_error():
    from schedule_risk.models import Task
    tasks = [Task(f"T{i:05d}", "", (f"T{i - 1:05d}",) if i else (), 1, 1, 1) for i in range(2000)]
    assert cpm(tasks).duration == 2000


def test_validation_errors(tmp_path):
    def bad(text):
        p = tmp_path / "t.csv"
        p.write_text("task_id,optimistic,most_likely,pessimistic,predecessors\n" + text, encoding="utf-8")
        with pytest.raises(DataError) as e:
            load_tasks(p)
        return str(e.value)
    assert "cycle" in bad("A,1,1,1,B\nB,1,1,1,A\n")
    assert "itself" in bad("A,1,1,1,A\n")
    assert "unknown predecessor" in bad("A,1,1,1,Z\n")
    assert "duplicate task_id" in bad("A,1,1,1,\nA,1,1,1,\n")
    assert "optimistic <= most_likely" in bad("A,3,2,4,\n")
    assert "row 2" in bad("A,-1,1,1,\n")
    assert "finite" in bad("A,nan,1,1,\n")


def test_bom_crlf_and_unicode(fix):
    tasks, _ = load_tasks(fix / "bom_crlf.csv")
    assert tasks[0].task_id == "A" and tasks[0].name == "Caf\u00e9"


def test_config_errors():
    with pytest.raises(DataError):
        Config(iterations=99)
    with pytest.raises(DataError):
        Config(budget=0)


def test_cli(fix, tmp_path):
    r = CliRunner()
    out = r.invoke(app, ["cpm", str(fix / "network.csv"), "--start-date", "2025-03-03"])
    assert out.exit_code == 0 and "Project duration: 13" in out.output and "2025-03-19" in out.output
    assert "A, B, D, F" in out.output
    out = r.invoke(app, ["cpm", str(fix / "network.csv"), "--start-date", "2025-03-03", "--holidays", "2025-03-12"])
    assert "2025-03-20" in out.output
    sim = ["simulate", str(fix / "single_risk.csv"), "--risks", str(fix / "single_risk_risks.csv")]
    assert r.invoke(app, sim + ["--iterations", "1000"]).exit_code == 0
    assert r.invoke(app, sim + ["--deadline-days", "5", "--deadline-date", "2025-03-19", "--start-date", "2025-03-03"]).exit_code == 2
    assert r.invoke(app, sim + ["--deadline-date", "2025-03-19"]).exit_code == 2
    assert r.invoke(app, sim + ["--iterations", "99"]).exit_code == 1
    assert r.invoke(app, ["validate", str(tmp_path / "missing.csv")]).exit_code == 1
    assert r.invoke(app, ["--version"]).exit_code == 0
    j1 = r.invoke(app, sim + ["--format", "json", "--iterations", "1000"]).output
    j2 = r.invoke(app, sim + ["--format", "json", "--iterations", "1000"]).output
    assert j1 == j2


def test_sample_properties(tmp_path):
    from schedule_risk.sample_data import generate
    assert generate(40, 42) == generate(40, 42)
    r = CliRunner()
    assert r.invoke(app, ["sample", "--out", str(tmp_path)]).exit_code == 0
    tasks, _ = load_tasks(tmp_path / "tasks.csv")
    risks = load_risks(tmp_path / "risks.csv", tasks)
    assert len(risks) >= 6
    assert sum(t.pessimistic >= 2 * t.most_likely for t in tasks) >= 5
    res = simulate(tasks, risks, Config())
    assert res.deadline_probability(res.cpm.duration) < 0.35
    assert res.contingency()[1] >= 10
    assert sum(0.05 < t.criticality < 0.95 for t in res.task_stats) >= 3
