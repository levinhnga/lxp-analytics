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
