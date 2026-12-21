from __future__ import annotations

import logging

import great_expectations as gx
import pandas as pd
from great_expectations.data_context.types.base import (
    DataContextConfig,
    InMemoryStoreBackendDefaults,
)

from airbyte.streams import STREAMS

logger = logging.getLogger(__name__)


class LandingQualityError(RuntimeError):
    pass


def validate_landing(tables: dict[str, list[dict]]) -> None:
    config = DataContextConfig(
        analytics_enabled=False,
        progress_bars={"globally": False},
        store_backend_defaults=InMemoryStoreBackendDefaults(),
    )
    context = gx.get_context(mode="ephemeral", project_config=config)
    source = context.data_sources.add_pandas(name="landing")
    asset = source.add_dataframe_asset(name="source_keys")
    batch_definition = asset.add_batch_definition_whole_dataframe("whole_table")
    suite = gx.ExpectationSuite(name="source_primary_key")
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="id"))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeUnique(column="id"))

    for stream in STREAMS:
        name = stream["name"]
        if [column.lower() for column in stream["primary_key"]] != ["id"]:
            raise LandingQualityError(f"Unsupported landing primary key for {name}")
        rows = tables[name]
        frame = pd.DataFrame({"id": [row.get("id") for row in rows]})
        batch = batch_definition.get_batch(batch_parameters={"dataframe": frame})
        result = batch.validate(
            suite, result_format={"result_format": "SUMMARY", "partial_unexpected_count": 0}
        )
        if not result.success:
            failures = [
                f"{item.expectation_config.type}: {item.result.get('unexpected_count', 'unknown')} invalid"
                for item in result.results
                if not item.success
            ]
            raise LandingQualityError(f"Landing quality check failed for {name}: {'; '.join(failures)}")
        logger.info("GX landing quality passed: %s (%d rows)", name, len(rows))
