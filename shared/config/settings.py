from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from shared.config.env import assert_private, parse_api_keys, parse_env_file
from shared.config.ollama import LOCAL_OLLAMA, require_local_ollama, require_qwen

DEFAULT_SECRETS = Path.home() / ".lxp-analytics" / "secrets.env"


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
    metabase_db_port: int
    bind_host: str
    analytics_url: str
    airbyte_url: str
    secrets_file: Path
    extract_page_size: int = 5000
    lxp_identity_tables: str = "aspnet"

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
            parquet_dir=Path(merged.get("PARQUET_DIR", str(Path.home() / ".lxp-analytics" / "parquet"))),
            models_dir=Path(merged.get("MODELS_DIR", str(Path.home() / ".lxp-analytics" / "models"))),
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
            metabase_db_port=int(merged.get("METABASE_DB_PORT", "5433")),
            bind_host=merged.get("BIND_HOST", "127.0.0.1"),
            analytics_url=merged.get("ANALYTICS_URL", "http://127.0.0.1:8091"),
            airbyte_url=merged.get("AIRBYTE_URL", "http://127.0.0.1:8000"),
            secrets_file=secrets_path,
            extract_page_size=_page_size(merged.get("EXTRACT_PAGE_SIZE", "5000")),
            lxp_identity_tables=merged.get("LXP_IDENTITY_TABLES", "aspnet"),
        )

    @classmethod
    def from_mapping(cls, values: dict[str, str]) -> Settings:
        return cls.load(environ=values, secrets_text="")


def _page_size(value: str) -> int:
    from pipeline.sqlserver import page_size

    return page_size(int(value))
