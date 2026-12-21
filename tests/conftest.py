from datetime import datetime, timezone
from pathlib import Path

import pytest

from shared.config.settings import Settings

ROOT = Path(__file__).resolve().parents[1]
TENANT = "9f8b6d2e-1c4a-4f3b-9e7d-0a1b2c3d4e5f"
OTHER = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
USER = "11111111-1111-1111-1111-111111111111"
NOW = datetime(2026, 12, 19, tzinfo=timezone.utc)


@pytest.fixture
def settings():
    return Settings.from_mapping(
        {
            "ANALYTICS_API_KEYS": f"{TENANT}:top-secret",
            "INTERNAL_TOKEN": "internal-token",
            "WEBHOOK_SIGNING_SECRET": "signing-secret",
            "POSTGRES_DSN": "postgresql://simzy_app:local@127.0.0.1:5433/simzy_data",
        }
    )
