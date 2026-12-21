from __future__ import annotations

import os
from urllib.parse import urlparse

LOCAL_OLLAMA = "http://127.0.0.1:11434"
PROVIDER_ENV_KEYS = (
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "GROQ_API_KEY",
    "MISTRAL_API_KEY",
    "OLLAMA_API_KEY",
    "AZURE_OPENAI_API_KEY",
)


def require_local_ollama(url: str) -> str:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "http" or host not in {"127.0.0.1", "localhost", "host.docker.internal", "ollama"}:
        raise ValueError("The Intelligent service only calls Ollama on this machine.")
    if parsed.username or parsed.password or parsed.query:
        raise ValueError("The Ollama URL cannot carry credentials.")
    port = parsed.port or 11434
    return f"http://{host}:{port}"


def require_qwen(model: str) -> str:
    if model == "qwen2.5":
        return "qwen2.5:3b"
    if not model.startswith("qwen2.5:"):
        raise ValueError("The only model is Qwen2.5.")
    return model


def strip_provider_keys() -> None:
    for name in PROVIDER_ENV_KEYS:
        os.environ.pop(name, None)
