from __future__ import annotations

from datetime import datetime

from sqlalchemy import String, cast, func, select

from api.analytics.infrastructure.models import (
    ai_usage,
    learning_activity,
    marketing_delivery,
    subscriptions,
    users,
)


def learners_by_country_stmt(tenant_id: str, reference: datetime | None):
    statement = (
        select(
            users.c.region,
            users.c.country,
            func.count().label("user_count"),
        )
        .where(
            users.c.tenant_id == tenant_id,
            users.c.is_active.is_(True),
            users.c.is_deleted.is_(False),
            users.c.is_anonymous.is_(False),
        )
        .group_by(users.c.region, users.c.country)
        .order_by(func.count().desc(), users.c.region, users.c.country)
    )
    if reference is not None:
        statement = statement.where(users.c.last_login_at >= reference)
    return statement


def learning_activity_stmt(tenant_id: str, reference: datetime | None, limit: int, offset: int):
    statement = (
        select(
            learning_activity.c.source_id,
            learning_activity.c.activity_kind,
            cast(learning_activity.c.user_id, String).label("user_id"),
            learning_activity.c.course_id,
            learning_activity.c.lesson_id,
            learning_activity.c.occurred_at,
            learning_activity.c.passed,
            learning_activity.c.runtime_ms,
        )
        .where(learning_activity.c.tenant_id == tenant_id)
        .order_by(learning_activity.c.occurred_at.desc().nulls_last())
        .limit(limit)
        .offset(offset)
    )
    if reference is not None:
        statement = statement.where(learning_activity.c.occurred_at >= reference)
    return statement


def subscriptions_stmt(tenant_id: str, limit: int, offset: int):
    return (
        select(
            subscriptions.c.subscription_id,
            cast(subscriptions.c.user_id, String).label("user_id"),
            subscriptions.c.package_name,
            subscriptions.c.is_paid,
            subscriptions.c.is_active,
            subscriptions.c.start_date,
            subscriptions.c.end_date,
            subscriptions.c.cancelled_at,
        )
        .where(subscriptions.c.tenant_id == tenant_id)
        .order_by(subscriptions.c.start_date.desc().nulls_last())
        .limit(limit)
        .offset(offset)
    )


def campaign_deliveries_stmt(tenant_id: str, limit: int, offset: int):
    return (
        select(
            marketing_delivery.c.delivery_id,
            marketing_delivery.c.campaign_id,
            marketing_delivery.c.status,
            marketing_delivery.c.sent_at,
            marketing_delivery.c.opened_at,
            marketing_delivery.c.clicked_at,
        )
        .where(marketing_delivery.c.tenant_id == tenant_id)
        .order_by(marketing_delivery.c.sent_at.desc().nulls_last())
        .limit(limit)
        .offset(offset)
    )


def prompt_usage_stmt(tenant_id: str):
    return (
        select(
            ai_usage.c.prompt_section_id,
            func.sum(ai_usage.c.request_count).label("request_count"),
        )
        .where(
            ai_usage.c.tenant_id == tenant_id,
            ai_usage.c.usage_scope == "prompt_log",
        )
        .group_by(ai_usage.c.prompt_section_id)
        .order_by(func.sum(ai_usage.c.request_count).desc(), ai_usage.c.prompt_section_id)
    )
