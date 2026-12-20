from uuid import uuid4

import polars as pl
import pyarrow.parquet as pq

from pipeline.parquet_store import ParquetSink, write_parquet
from pipeline.tables import TABLES_BY_NAME


def test_empty_frame_writes_a_parquet_file(tmp_path):
    write_parquet(tmp_path, {"tenants": []})
    assert (tmp_path / "tenants.parquet").is_file()


def test_parquet_sink_appends_pages(tmp_path):
    sink = ParquetSink(tmp_path, TABLES_BY_NAME["tenants"])
    sink.write(
        [
            {
                "tenant_id": "9f8b6d2e-1c4a-4f3b-9e7d-0a1b2c3d4e5f",
                "name": "Simzy",
                "slug": "simzy",
                "status": 1,
                "extracted_at": "2026-12-19T00:00:00+00:00",
            }
        ]
    )
    sink.close()
    assert (tmp_path / "tenants.parquet").is_file()


def test_typed_parquet_pages_handle_nulls_and_uuids(tmp_path):
    spec = TABLES_BY_NAME["tenants"]
    schema = {"tenant_id": pl.String, "name": pl.String, "slug": pl.String, "status": pl.Int64, "extracted_at": pl.String}
    sink = ParquetSink(tmp_path, spec, schema)
    tenant_id = uuid4()
    sink.write([{"tenant_id": tenant_id, "name": None, "slug": "one", "status": None, "extracted_at": "now"}] * 101)
    sink.write([{"tenant_id": tenant_id, "name": "Name", "slug": "two", "status": 125, "extracted_at": "now"}])
    sink.close()

    rows = pq.read_table(tmp_path / "tenants.parquet").to_pylist()
    assert rows[0]["tenant_id"] == str(tenant_id)
    assert rows[0]["status"] is None
    assert rows[-1]["status"] == 125
