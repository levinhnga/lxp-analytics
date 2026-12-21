from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from math import isfinite
from uuid import UUID

TEXT_COLUMNS = {"name", "slug", "timezone"}
UUID_COLUMNS = {"tenantid", "userid"}
BOOLEAN_COLUMNS = {"isactive", "isanonymous", "iscorrect", "iscorrectanswer", "isdelete", "isdeleted"}
DATETIME_COLUMNS = {
    "cancelledat", "clickedat", "completedat", "completeddate", "createddate", "enddate",
    "lastactivedate", "lastlogin", "openedat", "registrationdate", "sentat", "startdate", "startedat",
}
REQUIRED_VALUES = {
    "UserCourses": ("userid", "courseid"),
    "UserCourseCompletions": ("userid", "courseid"),
    "UserCourseActivityAnswerAttempts": ("userid",),
    "UserGlobalSubmissionLogs": ("userid",),
    "UserProjectSubmissionLogs": ("userid",),
    "UserInterviewQuestionAttempts": ("userid",),
    "UserSubscriptions": ("userid",),
    "PromptLogs": ("userid",),
    "UserAiUsages": ("userid",),
}
INTEGER_TYPES = frozenset({20, 21, 23})
TEXT_TYPES = frozenset({25, 1042, 1043})
DATETIME_TYPES = frozenset({1114, 1184})
NUMERIC_TYPES = INTEGER_TYPES | {700, 701, 1700}


def expected_types(stream: str, column: str) -> frozenset[int]:
    if column in UUID_COLUMNS or (column == "id" and stream in {"Tenants", "AppUsers"}):
        return TEXT_TYPES | {2950}
    if column in TEXT_COLUMNS:
        return TEXT_TYPES
    if column in BOOLEAN_COLUMNS:
        return INTEGER_TYPES | {16}
    if column in DATETIME_COLUMNS:
        return DATETIME_TYPES
    if column == "price":
        return NUMERIC_TYPES
    return INTEGER_TYPES


def _uuid(value) -> bool:
    try:
        UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return False
    return True


def _number(value) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float, Decimal)) and isfinite(value)


def valid_type(stream: str, column: str, value) -> bool:
    if value is None:
        return True
    if column in UUID_COLUMNS or (column == "id" and stream in {"Tenants", "AppUsers"}):
        return _uuid(value)
    if column in TEXT_COLUMNS:
        return isinstance(value, str)
    if column in BOOLEAN_COLUMNS:
        return isinstance(value, bool) or (isinstance(value, int) and value in (0, 1))
    if column in DATETIME_COLUMNS:
        return isinstance(value, datetime)
    if column == "price":
        return _number(value)
    return isinstance(value, int) and not isinstance(value, bool)


def nonnegative(value) -> bool:
    return value is None or not _number(value) or value >= 0


def ordered_dates(start, end) -> bool:
    if not isinstance(start, datetime) or not isinstance(end, datetime):
        return True
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    return start <= end


def reference_key(tenant, entity) -> tuple[str, str] | None:
    if tenant is None or entity is None:
        return None
    return str(tenant).lower(), str(entity).lower()
