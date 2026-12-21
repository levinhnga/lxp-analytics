from __future__ import annotations

import logging
from dataclasses import dataclass
from uuid import UUID, uuid4

import great_expectations as gx
import pandas as pd
from great_expectations.data_context.types.base import (
    DataContextConfig,
    InMemoryStoreBackendDefaults,
)

from airbyte.streams import STREAMS
from pipeline.gx.contracts import REQUIRED_VALUES, nonnegative, ordered_dates, reference_key, valid_type

logger = logging.getLogger(__name__)
MAX_SAMPLES = 1000
VOLUME_CHANGE_LIMIT = 0.5


class LandingQualityError(RuntimeError):
    pass


@dataclass(frozen=True)
class StreamResult:
    name: str
    row_count: int
    bad_count: int
    rule_counts: dict[str, int]
    warnings: tuple[str, ...]
    previous_count: int | None = None


@dataclass(frozen=True)
class Sample:
    stream: str
    source_id: str | None
    failed_rules: tuple[str, ...]


@dataclass(frozen=True)
class QualityReport:
    run_id: UUID
    streams: tuple[StreamResult, ...]
    samples: tuple[Sample, ...]
    critical_failures: tuple[str, ...]


def _volume_warning(current: int, previous: int | None) -> bool:
    if previous is None or current == previous:
        return False
    return previous == 0 or abs(current - previous) / previous > VOLUME_CHANGE_LIMIT


def validate_landing(
    tables: dict[str, list[dict]],
    previous: dict[str, int] | None = None,
    schema_warnings: dict[str, list[str]] | None = None,
) -> QualityReport:
    config = DataContextConfig(
        analytics_enabled=False,
        progress_bars={"globally": False},
        store_backend_defaults=InMemoryStoreBackendDefaults(),
    )
    context = gx.get_context(mode="ephemeral", project_config=config)
    source = context.data_sources.add_pandas(name="landing")
    asset = source.add_dataframe_asset(name="quality_checks")
    batch_definition = asset.add_batch_definition_whole_dataframe("whole_table")
    users = {reference_key(row.get("tenantid"), row.get("id")) for row in tables["AppUsers"]}
    courses = {reference_key(row.get("tenantid"), row.get("id")) for row in tables["Courses"]}
    users.discard(None)
    courses.discard(None)
    stream_results = []
    bad_samples: list[Sample] = []
    good_samples: list[Sample] = []
    critical_failures = []

    for stream in STREAMS:
        name = stream["name"]
        if [column.lower() for column in stream["primary_key"]] != ["id"]:
            raise LandingQualityError(f"Unsupported landing primary key for {name}")
        rows = tables[name]
        columns = [column.lower() for column in stream["columns"]]
        checks: dict[str, list[bool]] = {
            "invalid_type": [
                all(valid_type(name, column, row.get(column)) for column in columns)
                for row in rows
            ],
        }
        if "tenantid" in columns:
            checks["missing_tenant"] = [row.get("tenantid") is not None for row in rows]
        if name in REQUIRED_VALUES:
            checks["missing_required_value"] = [
                all(row.get(column) is not None for column in REQUIRED_VALUES[name]) for row in rows
            ]
        if name == "UserCourses":
            checks["unmatched_enrollment_user"] = [
                (key := reference_key(row.get("tenantid"), row.get("userid"))) is None or key in users
                for row in rows
            ]
            checks["unmatched_enrollment_course"] = [
                (key := reference_key(row.get("tenantid"), row.get("courseid"))) is None or key in courses
                for row in rows
            ]
        if name == "SubscriptionPrices":
            checks["negative_price"] = [nonnegative(row.get("price")) for row in rows]
        if name in {"UserGlobalSubmissionLogs", "UserProjectSubmissionLogs"}:
            checks["negative_runtime"] = [nonnegative(row.get("totalruntimems")) for row in rows]
            checks["invalid_date_range"] = [
                ordered_dates(row.get("startedat"), row.get("completedat")) for row in rows
            ]
        if name == "UserSubscriptions":
            checks["invalid_date_range"] = [
                ordered_dates(row.get("startdate"), row.get("enddate")) for row in rows
            ]

        frame = pd.DataFrame({"id": [row.get("id") for row in rows], **checks})
        batch = batch_definition.get_batch(batch_parameters={"dataframe": frame})
        suite = gx.ExpectationSuite(name=f"landing_{name}")
        suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="id"))
        suite.add_expectation(gx.expectations.ExpectColumnValuesToBeUnique(column="id"))
        for rule in checks:
            suite.add_expectation(gx.expectations.ExpectColumnValuesToBeInSet(column=rule, value_set=[True]))
        result = batch.validate(
            suite,
            result_format={"result_format": "COMPLETE", "partial_unexpected_count": 0},
        )
        issues: dict[int, list[str]] = {}
        rule_counts: dict[str, int] = {}
        for item in result.results:
            column = item.expectation_config.kwargs["column"]
            rule = (
                "id_not_null" if item.expectation_config.type == "expect_column_values_to_not_be_null"
                else "id_unique" if item.expectation_config.type == "expect_column_values_to_be_unique"
                else column
            )
            count = item.result.get("unexpected_count", 0)
            rule_counts[rule] = count
            if count:
                logger.warning("GX landing check failed: stream=%s rule=%s count=%d", name, rule, count)
                if rule in {"id_not_null", "id_unique"}:
                    critical_failures.append(f"{name}.{rule}: {count} invalid")
                for index in item.result["unexpected_index_list"]:
                    issues.setdefault(int(index), []).append(rule)

        warnings = list((schema_warnings or {}).get(name, ()))
        for warning in warnings:
            logger.warning("GX landing schema warning: stream=%s rule=%s", name, warning)
        prior = (previous or {}).get(name)
        if _volume_warning(len(rows), prior):
            warnings.append("volume_change")
            logger.warning("GX landing volume changed: stream=%s previous=%d current=%d", name, prior, len(rows))
        stream_results.append(StreamResult(name, len(rows), len(issues), rule_counts, tuple(warnings), prior))
        for index, row in enumerate(rows):
            failed_rules = tuple(sorted(issues.get(index, ())))
            candidates = bad_samples if failed_rules else good_samples
            if len(candidates) < MAX_SAMPLES:
                source_id = row.get("id")
                candidates.append(Sample(name, None if source_id is None else str(source_id), failed_rules))
        logger.info("GX landing quality: stream=%s good=%d bad=%d", name, len(rows) - len(issues), len(issues))

    bad_count = min(len(bad_samples), MAX_SAMPLES // 2)
    good_count = min(len(good_samples), MAX_SAMPLES - bad_count)
    bad_count = min(len(bad_samples), MAX_SAMPLES - good_count)
    samples = tuple(bad_samples[:bad_count] + good_samples[:good_count])
    return QualityReport(uuid4(), tuple(stream_results), samples, tuple(critical_failures))
