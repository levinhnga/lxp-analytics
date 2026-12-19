from __future__ import annotations

from pathlib import Path

from simzy_data.tables import TABLES_BY_NAME, assert_safe_records


def write_parquet(directory: Path, frames: dict[str, list[dict]]) -> None:
    import polars as pl

    directory.mkdir(parents=True, exist_ok=True)
    for name, records in frames.items():
        assert_safe_records(records)
        columns = TABLES_BY_NAME[name].columns
        if records:
            frame = pl.from_dicts(records)
        else:
            frame = pl.DataFrame({column: [] for column in columns})
        frame.write_parquet(directory / f"{name}.parquet")
