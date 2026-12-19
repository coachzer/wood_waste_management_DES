"""Shared factory fixtures for the monitoring test suite.

Each fixture returns a builder function that was previously duplicated across
test modules. They are factories (fixtures returning callables) so the tests
keep their inline call-with-arguments style unchanged.
"""

import pytest

from analysis._kpi_shared import flatten_namespaces
from analysis.layout import RUNS_FILENAME
from analysis.run_table import read_run_table, write_run_table


@pytest.fixture
def write_run():
    """Add one replication to the scenario's ``runs.csv``."""

    def _write_run(scenario_dir, inventory_policy, stock_strategy, seed, kpis):
        scenario_dir.mkdir(parents=True, exist_ok=True)
        path = scenario_dir / RUNS_FILENAME
        records = read_run_table(path) if path.exists() else []
        records.append({
            "scenario": scenario_dir.name,
            "inventory_policy": inventory_policy,
            "stock_strategy": stock_strategy,
            "replication_index": seed,
            "seed": seed,
            "kpis": flatten_namespaces(kpis),
        })
        write_run_table(path, records)

    return _write_run


@pytest.fixture
def write_summary():
    """Write a minimal summary.csv (the real header + a row per metric)."""

    def _write_summary(combo_dir, means):
        combo_dir.mkdir(parents=True, exist_ok=True)
        lines = ["metric,mean,stdev,ci95_low,ci95_high,count"]
        for metric, mean in means.items():
            lines.append(f"{metric},{mean},0,0,0,10")
        (combo_dir / "summary.csv").write_text("\n".join(lines), encoding="utf-8")

    return _write_summary


@pytest.fixture
def monitor_data():
    """Build a monitor_data carrying only products.by_type series per operator.

    ``per_operator`` is a list of ``{product: [cumulative series]}`` dicts, one
    per treatment operator.
    """

    def _monitor_data(per_operator):
        return {
            "processing_history": {
                f"op{i}": {"products": {"by_type": by_type}}
                for i, by_type in enumerate(per_operator)
            }
        }

    return _monitor_data
