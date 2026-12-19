from __future__ import annotations

import logging
logger = logging.getLogger("simzy.ai")


def trace_answer(settings, tenant_id: str, question: str, answer: str) -> None:
    base = getattr(settings, "langfuse_url", "") or ""
    if not base:
        return
    try:
        import httpx

        httpx.post(
            f"{base.rstrip('/')}/api/public/ingestion",
            json={
                "batch": [
                    {
                        "type": "trace-create",
                        "body": {
                            "name": "simzy-ask",
                            "metadata": {"tenantId": tenant_id},
                            "input": question,
                            "output": answer,
                        },
                    }
                ]
            },
            timeout=2.0,
        )
    except Exception as exc:
        logger.warning("local langfuse trace skipped: %s", type(exc).__name__)
