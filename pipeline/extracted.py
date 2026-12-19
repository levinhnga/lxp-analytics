from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Extracted:
    tenants: list[dict] = field(default_factory=list)
    users: list[dict] = field(default_factory=list)
    courses: list[dict] = field(default_factory=list)
    activities: list[dict] = field(default_factory=list)
    enrollments: list[dict] = field(default_factory=list)
    completions: list[dict] = field(default_factory=list)
    attempts: list[dict] = field(default_factory=list)
    submissions: list[dict] = field(default_factory=list)
    project_submissions: list[dict] = field(default_factory=list)
    interviews: list[dict] = field(default_factory=list)
    subscriptions: list[dict] = field(default_factory=list)
    recipients: list[dict] = field(default_factory=list)
    automations: list[dict] = field(default_factory=list)
    prompt_counts: list[dict] = field(default_factory=list)
    user_ai_usage: list[dict] = field(default_factory=list)
    tenant_ai_usage: list[dict] = field(default_factory=list)
