from uuid import UUID

import pytest

from shared.settings import Settings, parse_api_keys, parse_env_file, require_local_ollama, require_qwen
from tests.conftest import TENANT


def test_ollama_settings_reject_a_remote_model():
    with pytest.raises(ValueError):
        require_local_ollama("https://api.openai.com/v1")
    with pytest.raises(ValueError):
        require_qwen("gpt-4o")
    assert require_qwen("qwen2.5") == "qwen2.5:3b"
    assert require_qwen("qwen2.5:3b") == "qwen2.5:3b"
    assert parse_api_keys(f"{TENANT}:abc") == {"abc": str(UUID(TENANT))}


def test_env_file_parser_skips_comments():
    assert parse_env_file("# note\nOLLAMA_MODEL=qwen2.5:3b\n") == {"OLLAMA_MODEL": "qwen2.5:3b"}


def test_from_mapping_keeps_ollama_on_localhost():
    settings = Settings.from_mapping({"OLLAMA_BASE_URL": "http://127.0.0.1:11434"})
    assert settings.ollama_base_url == "http://127.0.0.1:11434"
    assert settings.ollama_model == "qwen2.5:3b"
