from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from pipeline.parquet_store import write_parquet
from pipeline.extracted import Extracted
from pipeline.transform import transform_all


def prepare_frames(extracted: Extracted, extracted_at: datetime | None = None) -> dict[str, list[dict]]:
    return transform_all(extracted, extracted_at or datetime.now(timezone.utc))


def land_and_load(extracted: Extracted, parquet_dir: Path, loader, full: bool, extracted_at: datetime | None = None):
    frames = prepare_frames(extracted, extracted_at)
    write_parquet(parquet_dir, frames)
    loader(frames, full)
    return frames
