from __future__ import annotations

import json
from typing import Any

from api.intelligent.domain.datasets import QUERIES, read_named_dataset
from api.intelligent.infrastructure.ollama.prompt import SYSTEM_PROMPT


def coerce_limit(limit: Any) -> int:
    if isinstance(limit, dict):
        limit = limit.get("default", 20)
    try:
        return int(limit)
    except (TypeError, ValueError):
        return 20


def _ollama_chat_url(base_url: str) -> str:
    trimmed = base_url.rstrip("/")
    if trimmed.endswith("/v1"):
        return trimmed
    return trimmed + "/v1"


def build_agent(base_url: str, model_name: str, tenant_id: str, reader):
    from pydantic_ai import Agent
    from pydantic_ai.models.ollama import OllamaModel
    from pydantic_ai.providers.ollama import OllamaProvider

    # The local provider requires a placeholder key after provider keys are removed.
    model = OllamaModel(
        model_name,
        provider=OllamaProvider(base_url=_ollama_chat_url(base_url), api_key="local-no-key"),
    )
    agent = Agent(
        model,
        system_prompt=SYSTEM_PROMPT + " Datasets: " + ", ".join(sorted(QUERIES)),
    )

    @agent.tool_plain
    def read_dataset(name: str, limit: Any = 20) -> str:
        try:
            rows = read_named_dataset(reader, tenant_id, name, coerce_limit(limit))
        except PermissionError:
            return "dataset is not available"
        return json.dumps(rows, default=str)

    return agent
