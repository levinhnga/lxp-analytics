from uuid import UUID

from shared.config.env import parse_api_keys, parse_env_file
from tests.conftest import TENANT


def test_env_file_parser_skips_comments():
    assert parse_env_file("# note\nOLLAMA_MODEL=qwen2.5:3b\n") == {"OLLAMA_MODEL": "qwen2.5:3b"}


def test_api_keys_map_to_one_tenant():
    assert parse_api_keys(f"{TENANT}:abc") == {"abc": str(UUID(TENANT))}
