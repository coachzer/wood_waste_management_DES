"""``runs.csv``: one row per replication with its identity and flat KPIs.

Leaf module (standard library only), so every post-hoc report can read it.
"""
import csv
from pathlib import Path
from typing import Dict, Iterable, List

IDENTITY_COLUMNS = ("scenario", "inventory_policy", "stock_strategy", "replication_index", "seed")
_TEXT_COLUMNS = ("scenario", "inventory_policy", "stock_strategy")


def write_run_table(path: Path, records: Iterable[dict]) -> None:
    """Write ``records``, each holding ``IDENTITY_COLUMNS`` and a flat ``kpis`` dict.

    Columns are the union of KPI keys in first-seen order. ``None`` and absent KPIs
    are empty cells. Floats keep their shortest exact form, so they read back unchanged.
    """
    records = list(records)
    kpi_columns = list(dict.fromkeys(key for record in records for key in record["kpis"]))
    for record in records:
        nested = [key for key, value in record["kpis"].items() if isinstance(value, (dict, list))]
        if nested:
            raise TypeError(f"runs.csv needs flat KPIs, got nested values for {nested}")
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow([*IDENTITY_COLUMNS, *kpi_columns])
        for record in records:
            writer.writerow(
                [record[column] for column in IDENTITY_COLUMNS]
                + [record["kpis"].get(column) for column in kpi_columns]
            )


def _parse_number(cell: str):
    if cell == "":
        return None
    try:
        return int(cell)
    except ValueError:
        return float(cell)


def read_run_table(path: Path) -> List[Dict]:
    """Read the records ``write_run_table`` wrote; empty KPI cells come back as ``None``."""
    records = []
    with open(path, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            record = {
                column: row.pop(column) if column in _TEXT_COLUMNS else int(row.pop(column))
                for column in IDENTITY_COLUMNS
            }
            record["kpis"] = {key: _parse_number(cell) for key, cell in row.items()}
            records.append(record)
    return records
