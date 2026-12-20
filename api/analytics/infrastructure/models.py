from __future__ import annotations

from sqlalchemy import BigInteger, Boolean, Column, DateTime, Integer, MetaData, Table, Text
from sqlalchemy.dialects.postgresql import UUID

metadata = MetaData()

users = Table(
    "users",
    metadata,
    Column("tenant_id", UUID(as_uuid=False), nullable=False),
    Column("user_id", UUID(as_uuid=False), nullable=False),
    Column("region", Text, nullable=False),
    Column("country", Text, nullable=False),
    Column("is_active", Boolean, nullable=False),
    Column("is_deleted", Boolean, nullable=False),
    Column("is_anonymous", Boolean, nullable=False),
    Column("last_login_at", DateTime(timezone=True)),
    schema="mart",
)

learning_activity = Table(
    "learning_activity",
    metadata,
    Column("tenant_id", UUID(as_uuid=False), nullable=False),
    Column("source_id", Text, nullable=False),
    Column("activity_kind", Text, nullable=False),
    Column("user_id", UUID(as_uuid=False), nullable=False),
    Column("course_id", Integer),
    Column("lesson_id", Integer),
    Column("occurred_at", DateTime(timezone=True)),
    Column("passed", Boolean),
    Column("runtime_ms", Integer),
    schema="mart",
)

subscriptions = Table(
    "subscriptions",
    metadata,
    Column("tenant_id", UUID(as_uuid=False), nullable=False),
    Column("subscription_id", Integer, nullable=False),
    Column("user_id", UUID(as_uuid=False), nullable=False),
    Column("package_name", Text),
    Column("is_paid", Boolean, nullable=False),
    Column("is_active", Boolean, nullable=False),
    Column("start_date", DateTime(timezone=True)),
    Column("end_date", DateTime(timezone=True)),
    Column("cancelled_at", DateTime(timezone=True)),
    schema="mart",
)

marketing_delivery = Table(
    "marketing_delivery",
    metadata,
    Column("tenant_id", UUID(as_uuid=False), nullable=False),
    Column("delivery_id", Text, nullable=False),
    Column("campaign_id", Integer),
    Column("status", Text, nullable=False),
    Column("sent_at", DateTime(timezone=True)),
    Column("opened_at", DateTime(timezone=True)),
    Column("clicked_at", DateTime(timezone=True)),
    schema="mart",
)

ai_usage = Table(
    "ai_usage",
    metadata,
    Column("tenant_id", UUID(as_uuid=False), nullable=False),
    Column("prompt_section_id", Integer, nullable=False),
    Column("usage_scope", Text, nullable=False),
    Column("request_count", BigInteger, nullable=False),
    schema="mart",
)
