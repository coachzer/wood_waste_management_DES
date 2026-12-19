"""Run data on disk: runs.csv, raw_NNN.json.gz and manifest.json."""
import json

import pytest

import main
from analysis.run_table import read_run_table, write_run_table
from models.enums import InventoryPolicy, StockStrategy
from persistence.manifest import input_hashes
from persistence.serialization import RAW_PAYLOAD_KEYS, read_raw_run, write_raw_run


def _record(index, kpis):
    return {
        "scenario": "Baseline",
        "inventory_policy": "push",
        "stock_strategy": "on_demand",
        "replication_index": index,
        "seed": 10 + index,
        "kpis": kpis,
    }


@pytest.fixture
def stub_simulation(monkeypatch):
    monitor_data = {key: {} for key in RAW_PAYLOAD_KEYS}
    monkeypatch.setattr(main, "run_single_simulation", lambda **_: {"monitor_data": monitor_data})
    monkeypatch.setattr(main, "extract_kpis", lambda _: {"total_system_cost": 0.1 + 0.2, "bullwhip": {"x": None}})


def test_run_table_round_trips_exactly(tmp_path):
    records = [_record(0, {"a": 0.1 + 0.2, "b": None, "n": 3}), _record(1, {"a": 1e-17, "b": 2.0, "n": 4})]
    write_run_table(tmp_path / "runs.csv", records)
    assert read_run_table(tmp_path / "runs.csv") == records


def test_run_table_rejects_nested_kpis(tmp_path):
    with pytest.raises(TypeError, match="bullwhip"):
        write_run_table(tmp_path / "runs.csv", [_record(0, {"bullwhip": {"x": 1.0}})])


def test_raw_run_round_trips_with_stable_bytes(tmp_path):
    monitor_data = {key: {"series": [1.5, None]} for key in RAW_PAYLOAD_KEYS}
    for name in ("a.json.gz", "b.json.gz"):
        write_raw_run(tmp_path / name, monitor_data)
    assert read_raw_run(tmp_path / "a.json.gz") == monitor_data
    assert (tmp_path / "a.json.gz").read_bytes() == (tmp_path / "b.json.gz").read_bytes()


def test_failed_raw_write_stops_the_run(tmp_path, stub_simulation):
    with pytest.raises(OSError):
        main._run_baseline_replication_task(
            "Baseline", InventoryPolicy.PUSH, StockStrategy.ON_DEMAND, 1, 0, tmp_path / "missing" / "raw_000.json.gz"
        )


def test_batch_saves_all_kpis_some_raw_and_a_manifest(tmp_path, stub_simulation):
    stale = tmp_path / "Baseline" / "push__on_demand" / "raw_009.json.gz"
    stale.parent.mkdir(parents=True)
    stale.write_bytes(b"old")

    main.run_monte_carlo_baseline(replications=3, scenario_filter="Baseline", out_root=tmp_path, raw_replications=2)

    scenario_dir = tmp_path / "Baseline"
    records = read_run_table(scenario_dir / "runs.csv")
    assert len(records) == 18
    assert records[0]["kpis"] == {"total_system_cost": 0.1 + 0.2, "bullwhip.x": None}
    raw_names = sorted(path.name for path in stale.parent.glob("raw_*"))
    assert raw_names == ["raw_000.json.gz", "raw_001.json.gz"]
    manifest = json.loads((scenario_dir / "manifest.json").read_text())
    assert manifest["settings"]["replications"] == 3
    assert manifest["settings"]["raw_replications"] == 2
    assert manifest["scenario_config"]["name"] == "Baseline"
    assert manifest["input_sha256"] == input_hashes()
    assert "data/demand.json" in manifest["input_sha256"]


def test_interrupted_batch_leaves_no_manifest(tmp_path, stub_simulation, monkeypatch):
    main.run_monte_carlo_baseline(replications=1, scenario_filter="Baseline", out_root=tmp_path)
    assert (tmp_path / "Baseline" / "manifest.json").exists()

    def fail(*_):
        raise OSError("disk full")

    monkeypatch.setattr(main, "write_run_table", fail)
    with pytest.raises(OSError, match="disk full"):
        main.run_monte_carlo_baseline(replications=1, scenario_filter="Baseline", out_root=tmp_path)
    assert not (tmp_path / "Baseline" / "manifest.json").exists()
