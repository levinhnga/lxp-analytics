from __future__ import annotations

from api.intelligent.infrastructure.ollama.agent import build_agent
from api.intelligent.infrastructure.ollama.snapshot import SnapshotTracker
from shared.config.ollama import strip_provider_keys


def answer_with_ollama(settings, tenant_id: str, question: str, reader) -> str:
    strip_provider_keys()
    tracker = SnapshotTracker(reader)
    agent = build_agent(settings.ollama_base_url, settings.ollama_model, tenant_id, tracker.read)
    result = agent.run_sync(question)
    if tracker.unavailable_reason:
        return tracker.unavailable_reason
    output = getattr(result, "output", None)
    if output is None:
        output = getattr(result, "data", "")
    return tracker.append_snapshot(str(output))
