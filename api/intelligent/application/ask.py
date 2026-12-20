from __future__ import annotations

from api.intelligent.infrastructure.ollama import answer_with_ollama
from api.intelligent.infrastructure.postgres import postgres_reader


def ask_tenant(settings, tenant_id: str, question: str) -> str:
    return answer_with_ollama(settings, tenant_id, question, postgres_reader(settings.postgres_dsn))
