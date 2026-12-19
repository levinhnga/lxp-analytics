from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse
from uuid import UUID

DEFAULT_SECRETS = Path.home() / ".simzy-data" / "secrets.env"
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


def parse_env_file(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def parse_api_keys(raw: str) -> dict[str, str]:
    """Map a raw API key to the one tenant it may read."""
    keys: dict[str, str] = {}
    if not raw.strip():
        return keys
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        if ":" not in item:
            raise ValueError("API keys must look like <tenant-uuid>:<key>")
        tenant, key = item.split(":", 1)
        tenant = str(UUID(tenant.strip()))
        key = key.strip()
        if not key:
            raise ValueError("API keys must look like <tenant-uuid>:<key>")
        keys[key] = tenant
    return keys


def require_local_ollama(url: str) -> str:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "http" or host not in {"127.0.0.1", "localhost"}:
        raise ValueError("The AI service only calls Ollama on localhost.")
    if parsed.username or parsed.password or parsed.query:
        raise ValueError("The Ollama URL cannot carry credentials.")
    port = parsed.port or 11434
    return f"http://{host}:{port}"


def require_local_langfuse(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "http" or host not in {"127.0.0.1", "localhost"}:
        raise ValueError("Langfuse must stay on localhost.")
    if parsed.username or parsed.password or parsed.query:
        raise ValueError("The Langfuse URL cannot carry credentials.")
    port = parsed.port or 3002
    return f"http://{host}:{port}"


def require_qwen(model: str) -> str:
    if model == "qwen2.5":
        return "qwen2.5:3b"
    if not model.startswith("qwen2.5:"):
        raise ValueError("The only model is Qwen2.5.")
    return model


def assert_private(path: Path) -> None:
    mode = path.stat().st_mode & 0o777
    if mode & 0o077:
        raise PermissionError(f"{path} must be mode 600")


def strip_provider_keys() -> None:
    for name in PROVIDER_ENV_KEYS:
        os.environ.pop(name, None)


@dataclass(frozen=True)
class Settings:
    postgres_dsn: str
    valkey_url: str
    parquet_dir: Path
    models_dir: Path
    lxp_sql_connection: str
    ollama_base_url: str
    ollama_model: str
    api_keys: dict[str, str]
    internal_token: str
    webhook_secret: str
    completion_cutoff: float
    inactivity_days: int
    subscription_ending_days: int
    metabase_url: str
    metabase_admin_email: str
    metabase_admin_password: str
    metabase_reader_password: str
    metabase_db_host: str
    langfuse_url: str
    secrets_file: Path

    @classmethod
    def load(cls, environ: dict[str, str] | None = None, secrets_text: str | None = None) -> Settings:
        env = dict(os.environ if environ is None else environ)
        secrets_path = Path(env.get("SIMZY_SECRETS_FILE", str(DEFAULT_SECRETS)))
        file_values: dict[str, str] = {}
        if secrets_text is None:
            if secrets_path.is_file():
                assert_private(secrets_path)
                file_values = parse_env_file(secrets_path.read_text())
        else:
            file_values = parse_env_file(secrets_text)

        merged = dict(file_values)
        for key, value in env.items():
            if value != "":
                merged[key] = value

        return cls(
            postgres_dsn=merged.get("POSTGRES_DSN", ""),
            valkey_url=merged.get("VALKEY_URL", "redis://127.0.0.1:6379/0"),
            parquet_dir=Path(merged.get("PARQUET_DIR", str(Path.home() / ".simzy-data" / "parquet"))),
            models_dir=Path(merged.get("MODELS_DIR", str(Path.home() / ".simzy-data" / "models"))),
            lxp_sql_connection=merged.get("LXP_SQL_CONNECTION", ""),
            ollama_base_url=require_local_ollama(merged.get("OLLAMA_BASE_URL", LOCAL_OLLAMA)),
            ollama_model=require_qwen(merged.get("OLLAMA_MODEL", "qwen2.5:3b")),
            api_keys=parse_api_keys(merged.get("ANALYTICS_API_KEYS", "")),
            internal_token=merged.get("INTERNAL_TOKEN", ""),
            webhook_secret=merged.get("WEBHOOK_SIGNING_SECRET", ""),
            completion_cutoff=float(merged.get("COMPLETION_CUTOFF", "0.4")),
            inactivity_days=int(merged.get("INACTIVITY_DAYS", "14")),
            subscription_ending_days=int(merged.get("SUBSCRIPTION_ENDING_DAYS", "7")),
            metabase_url=merged.get("METABASE_URL", "http://127.0.0.1:3000"),
            metabase_admin_email=merged.get("METABASE_ADMIN_EMAIL", "admin@simzy.local"),
            metabase_admin_password=merged.get("METABASE_ADMIN_PASSWORD", ""),
            metabase_reader_password=merged.get("METABASE_READER_PASSWORD", ""),
            metabase_db_host=merged.get("METABASE_DB_HOST", "127.0.0.1"),
            langfuse_url=require_local_langfuse(merged.get("LANGFUSE_URL", "")),
            secrets_file=secrets_path,
        )

    @classmethod
    def from_mapping(cls, values: dict[str, str]) -> Settings:
        return cls.load(environ=values, secrets_text="")
