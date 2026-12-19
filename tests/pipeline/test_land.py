from pipeline.land import land_and_load, prepare_frames
from pipeline.extracted import Extracted
from tests.conftest import NOW


def test_land_and_load_writes_parquet_and_calls_the_loader(tmp_path):
    seen = {}

    def loader(frames, full):
        seen["full"] = full
        seen["names"] = set(frames)

    frames = land_and_load(Extracted(), tmp_path, loader, True, NOW)
    assert seen["full"] is True
    assert "users" in seen["names"]
    assert frames["users"] == []
    assert (tmp_path / "users.parquet").is_file()
    assert prepare_frames(Extracted(), NOW)["tenants"] == []
