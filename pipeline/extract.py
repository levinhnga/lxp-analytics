from __future__ import annotations

from pipeline.extracted import Extracted
from pipeline.sources import SOURCES_BY_NAME
from pipeline.sqlserver import DEFAULT_PAGE_SIZE, connect_lxp, fetch, iter_pages

__all__ = ["connect_lxp", "extract_all", "extract_pages", "fetch"]


def extract_pages(connection, source_name: str, page_size: int = DEFAULT_PAGE_SIZE, cursor: str | None = None):
    source = SOURCES_BY_NAME[source_name]
    yield from iter_pages(connection, source.statement, source.keys, page_size, cursor)


def extract_all(connection, page_size: int = DEFAULT_PAGE_SIZE) -> Extracted:
    extracted = Extracted()
    for name in (
        "tenants",
        "users",
        "courses",
        "activities",
        "enrollments",
        "completions",
        "attempts",
        "submissions",
        "project_submissions",
        "interviews",
        "subscriptions",
        "recipients",
        "automations",
        "prompt_counts",
        "user_ai_usage",
        "tenant_ai_usage",
    ):
        rows: list[dict] = []
        for page in extract_pages(connection, name, page_size):
            rows.extend(page)
        setattr(extracted, name, rows)
    return extracted
