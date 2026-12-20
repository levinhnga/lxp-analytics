from __future__ import annotations

import json
from typing import Any

from api.intelligent.domain.datasets import QUERIES, read_named_dataset
from shared.ollama import strip_provider_keys

SYSTEM_PROMPT = (
    "You answer operator questions about one tenant's learning metrics. "
    "Use only the read_dataset tool and only the dataset names you were given. "
    "Call read_dataset with a dataset name and an integer limit, for example "
    '{"name":"kpi.active_learners","limit":20}. '
    "If the tool returns [], that metric has no rows yet; say the count is 0. "
    "Do not invent numbers. Do not repeat the same dataset call. "
    "Recommendations are suggestions. "
    "Applying an audience still happens in lxp-api. "
    "Do not ask for card numbers, passwords, prompts, source code, or message bodies."
)


def coerce_limit(limit: Any) -> int:
    if isinstance(limit, dict):
        limit = limit.get("default", 20)
    try:
        return int(limit)
    except (TypeError, ValueError):
        return 20


def answer_with_ollama(settings, tenant_id: str, question: str, reader) -> str:
    strip_provider_keys()
    agent = _build_agent(settings.ollama_base_url, settings.ollama_model, tenant_id, reader)
    result = agent.run_sync(question)
    output = getattr(result, "output", None)
    if output is None:
        output = getattr(result, "data", "")
    return str(output)


def _ollama_chat_url(base_url: str) -> str:
    trimmed = base_url.rstrip("/")
    if trimmed.endswith("/v1"):
        return trimmed
    return trimmed + "/v1"


def _build_agent(base_url: str, model_name: str, tenant_id: str, reader):
    from pydantic_ai import Agent
    from pydantic_ai.models.ollama import OllamaModel
    from pydantic_ai.providers.ollama import OllamaProvider

    # Local Ollama does not use a provider key. The OpenAI client still
    # requires a non-empty placeholder, and strip_provider_keys already
    # removed OLLAMA_API_KEY so this cannot pick up a cloud credential.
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
