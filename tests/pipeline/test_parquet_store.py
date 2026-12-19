from pipeline.parquet_store import write_parquet


def test_empty_frame_writes_a_parquet_file(tmp_path):
    write_parquet(tmp_path, {"tenants": []})
    assert (tmp_path / "tenants.parquet").is_file()
