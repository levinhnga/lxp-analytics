from __future__ import annotations

import logging
from datetime import datetime, timezone
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row

from airbyte.streams import STREAMS
from pipeline.gx.contracts import expected_types
from pipeline.load import copy_records, finish_load, truncate_staging
from pipeline.parquet_store import export_raw_parquet
from pipeline.sources import SOURCES
from pipeline.tables import TABLES_BY_NAME
from pipeline.transform import transform_source
from shared.database.sqlserver import identity_users_table

logger = logging.getLogger(__name__)


class LandingSchemaError(RuntimeError):
    def __init__(self, stream: str, message: str):
        super().__init__(message)
        self.stream = stream


def load_from_landing(settings) -> tuple[list[str], UUID]:
    from pipeline.gx.history import previous_counts, save_report
    from pipeline.gx.validation import LandingQualityError, QualityReport, validate_landing

    extracted_at = datetime.now(timezone.utc)
    with psycopg.connect(settings.postgres_dsn) as warehouse:
        try:
            tables, schema_warnings = _read_landing(warehouse, settings.lxp_identity_tables)
        except LandingSchemaError as error:
            report = QualityReport(uuid4(), (), (), (str(error),))
            save_report(warehouse, report)
            warehouse.commit()
            raise
        report = validate_landing(tables, previous_counts(warehouse), schema_warnings)
        save_report(warehouse, report)
        warehouse.commit()
        logger.info("GX quality run recorded: %s", report.run_id)
        if report.critical_failures:
            raise LandingQualityError("; ".join(report.critical_failures))
        loaded: set[str] = set()
        with warehouse.transaction():
            truncate_staging(warehouse)
            for source in SOURCES:
                rows = _source_rows(source.name, tables)
                records = transform_source(source.name, rows, extracted_at)
                if records:
                    copy_records(warehouse, TABLES_BY_NAME[source.table], records)
                    loaded.add(source.table)
            finish_load(warehouse, loaded, frozenset())
        export_raw_parquet(warehouse, settings.parquet_dir, settings.extract_page_size)
        return [str(row[0]) for row in warehouse.execute("SELECT tenant_id FROM raw.tenants")], report.run_id


def _read_landing(connection, identity_tables: str) -> tuple[dict[str, list[dict]], dict[str, list[str]]]:
    names = [
        row[0]
        for row in connection.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'landing'
            """
        )
    ]
    if not names:
        raise LandingSchemaError("landing", "Airbyte landing schema is empty")
    found = {name.lower(): name for name in names}
    tables: dict[str, list[dict]] = {}
    schema_warnings: dict[str, list[str]] = {}
    for stream in STREAMS:
        logical = stream["name"]
        expected = identity_users_table(identity_tables) if logical == "AppUsers" else logical
        physical = found.get(expected.lower())
        if physical is None:
            raise LandingSchemaError(logical, f"Airbyte landing table {expected} is missing")
        with connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(f'SELECT * FROM landing."{physical}"')
            available = {column.name.lower() for column in cursor.description}
            expected_columns = {column.lower() for column in stream["columns"]}
            missing = expected_columns - available
            if missing:
                raise LandingSchemaError(
                    logical, f"Airbyte landing table {expected} is missing required columns: {', '.join(sorted(missing))}"
                )
            type_warnings = [
                f"invalid_schema_type:{column.name.lower()}:{column.type_code}"
                for column in cursor.description
                if column.name.lower() in expected_columns
                and column.type_code not in expected_types(logical, column.name.lower())
            ]
            if type_warnings:
                schema_warnings[logical] = type_warnings
            tables[logical] = [_normalize(row) for row in cursor.fetchall()]
    return tables, schema_warnings


def _normalize(row: dict) -> dict:
    return {str(key).lower(): value for key, value in row.items() if not str(key).startswith("_airbyte")}


def _get(row: dict, *names: str):
    for name in names:
        if name.lower() in row and row[name.lower()] is not None:
            return row[name.lower()]
    for name in names:
        if name.lower() in row:
            return row[name.lower()]
    return None


def _source_rows(source_name: str, tables: dict[str, list[dict]]) -> list[dict]:
    if source_name == "tenants":
        return [
            {
                "tenant_id": _get(row, "id"),
                "name": _get(row, "name"),
                "slug": _get(row, "slug"),
                "status": _get(row, "status"),
            }
            for row in tables["Tenants"]
            if not _truthy(_get(row, "isdeleted"))
        ]
    if source_name == "users":
        return [
            {
                "tenant_id": _get(row, "tenantid"),
                "user_id": _get(row, "id"),
                "time_zone": _get(row, "timezone"),
                "is_active": _get(row, "isactive"),
                "is_deleted": _get(row, "isdelete"),
                "is_anonymous": _get(row, "isanonymous"),
                "created_at": _get(row, "createddate"),
                "last_login_at": _get(row, "lastlogin"),
            }
            for row in tables["AppUsers"]
            if _get(row, "tenantid") is not None
        ]
    if source_name == "courses":
        names = _course_names(tables["CourseTranslations"])
        return [
            {
                "tenant_id": _get(row, "tenantid"),
                "course_id": _get(row, "id"),
                "name": names.get(str(_get(row, "id"))),
                "is_active": _get(row, "isactive"),
                "is_deleted": _get(row, "isdeleted"),
                "course_type": _get(row, "coursetype"),
                "created_at": _get(row, "createddate"),
            }
            for row in tables["Courses"]
            if _get(row, "tenantid") is not None
        ]
    if source_name == "activities":
        return [
            {
                "tenant_id": _get(row, "tenantid"),
                "activity_id": _get(row, "id"),
                "course_id": _get(row, "courseid"),
                "lesson_id": _get(row, "courselessonid"),
                "activity_type": _get(row, "courseactivitytype"),
            }
            for row in tables["CourseActivities"]
            if _get(row, "tenantid") is not None
        ]
    if source_name == "enrollments":
        return [
            {
                "tenant_id": _get(row, "tenantid"),
                "enrollment_id": _get(row, "id"),
                "user_id": _get(row, "userid"),
                "course_id": _get(row, "courseid"),
                "status": _get(row, "activestatus"),
                "registered_at": _get(row, "registrationdate"),
                "last_active_at": _get(row, "lastactivedate"),
            }
            for row in tables["UserCourses"]
            if _get(row, "tenantid") is not None
        ]
    if source_name == "completions":
        return [
            {
                "tenant_id": _get(row, "tenantid"),
                "completion_id": _get(row, "id"),
                "user_id": _get(row, "userid"),
                "course_id": _get(row, "courseid"),
                "completed_at": _get(row, "completeddate"),
            }
            for row in tables["UserCourseCompletions"]
            if _get(row, "tenantid") is not None
        ]
    if source_name == "attempts":
        return [
            {
                "tenant_id": _get(row, "tenantid"),
                "attempt_id": _get(row, "id"),
                "user_id": _get(row, "userid"),
                "course_id": _get(row, "courseid"),
                "lesson_id": _get(row, "courselessonid"),
                "is_correct": _get(row, "iscorrectanswer"),
                "occurred_at": _get(row, "createddate"),
            }
            for row in tables["UserCourseActivityAnswerAttempts"]
            if _get(row, "tenantid") is not None
        ]
    if source_name == "submissions":
        return [_submission_row(row, "linkedentityid") for row in tables["UserGlobalSubmissionLogs"] if _get(row, "tenantid") is not None]
    if source_name == "project_submissions":
        return [_submission_row(row, "projectid") for row in tables["UserProjectSubmissionLogs"] if _get(row, "tenantid") is not None]
    if source_name == "interviews":
        return [
            {
                "tenant_id": _get(row, "tenantid"),
                "attempt_id": _get(row, "id"),
                "user_id": _get(row, "userid"),
                "is_correct": _get(row, "iscorrect"),
                "occurred_at": _get(row, "createddate"),
            }
            for row in tables["UserInterviewQuestionAttempts"]
            if _get(row, "tenantid") is not None
        ]
    if source_name == "subscriptions":
        packages = {str(_get(row, "id")): _get(row, "name") for row in tables["SubscriptionPackages"]}
        prices = {str(_get(row, "id")): _get(row, "price") for row in tables["SubscriptionPrices"]}
        return [
            {
                "tenant_id": _get(row, "tenantid"),
                "subscription_id": _get(row, "id"),
                "user_id": _get(row, "userid"),
                "package_id": _get(row, "subscriptionpackageid"),
                "package_name": packages.get(str(_get(row, "subscriptionpackageid"))),
                "is_active": _get(row, "isactive"),
                "start_date": _get(row, "startdate"),
                "end_date": _get(row, "enddate"),
                "cancelled_at": _get(row, "cancelledat"),
                "price": prices.get(str(_get(row, "subscriptionpriceid"))),
            }
            for row in tables["UserSubscriptions"]
            if _get(row, "tenantid") is not None
        ]
    if source_name == "recipients":
        return [
            {
                "tenant_id": _get(row, "tenantid"),
                "recipient_id": _get(row, "id"),
                "campaign_id": _get(row, "campaignid"),
                "automation_id": _get(row, "automationid"),
                "user_id": _get(row, "userid"),
                "status": _get(row, "status"),
                "sent_at": _get(row, "sentat"),
                "opened_at": _get(row, "openedat"),
                "clicked_at": _get(row, "clickedat"),
            }
            for row in tables["CampaignRecipients"]
            if _get(row, "tenantid") is not None
        ]
    if source_name == "automations":
        return [
            {
                "tenant_id": _get(row, "tenantid"),
                "delivery_id": _get(row, "id"),
                "automation_id": _get(row, "automationid"),
                "user_id": _get(row, "userid"),
                "sent_at": _get(row, "sentat"),
            }
            for row in tables["AutomationDeliveries"]
            if _get(row, "tenantid") is not None
        ]
    if source_name == "prompt_counts":
        counts: dict[tuple, int] = {}
        for row in tables["PromptLogs"]:
            tenant = _get(row, "tenantid")
            user = _get(row, "userid")
            section = _get(row, "promptsectionid")
            if tenant is None:
                continue
            key = (tenant, user, section)
            counts[key] = counts.get(key, 0) + 1
        return [
            {
                "tenant_id": tenant,
                "user_id": user,
                "prompt_section_id": section,
                "request_count": count,
            }
            for (tenant, user, section), count in counts.items()
        ]
    if source_name == "user_ai_usage":
        return [
            {
                "tenant_id": _get(row, "tenantid"),
                "user_id": _get(row, "userid"),
                "daily_request_count": _get(row, "dailyrequestcount"),
                "monthly_request_count": _get(row, "monthlyrequestcount"),
            }
            for row in tables["UserAiUsages"]
            if _get(row, "tenantid") is not None
        ]
    if source_name == "tenant_ai_usage":
        return [
            {
                "tenant_id": _get(row, "tenantid"),
                "daily_request_count": _get(row, "dailyrequestcount"),
                "monthly_request_count": _get(row, "monthlyrequestcount"),
            }
            for row in tables["TenantAiUsages"]
            if _get(row, "tenantid") is not None
        ]
    raise RuntimeError(f"Unknown source {source_name}")


def _submission_row(row: dict, linked_key: str) -> dict:
    return {
        "tenant_id": _get(row, "tenantid"),
        "submission_id": _get(row, "id"),
        "user_id": _get(row, "userid"),
        "linked_entity_id": _get(row, linked_key),
        "result_type": _get(row, "submissionresulttype"),
        "runtime_ms": _get(row, "totalruntimems"),
        "occurred_at": _get(row, "completedat") or _get(row, "startedat"),
    }


def _course_names(rows: list[dict]) -> dict[str, str]:
    chosen: dict[str, tuple] = {}
    for row in rows:
        course_id = _get(row, "courseid")
        name = _get(row, "name")
        if course_id is None or not name:
            continue
        language = _get(row, "languageid") or 0
        current = chosen.get(str(course_id))
        if current is None or language < current[0]:
            chosen[str(course_id)] = (language, str(name))
    return {course_id: name for course_id, (_language, name) in chosen.items()}


def _truthy(value) -> bool:
    if isinstance(value, bool):
        return value
    if value in (1, "1", "true", "True"):
        return True
    return False
