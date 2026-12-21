import pytest

from shared.config.ollama import require_local_ollama, require_qwen


def test_ollama_settings_reject_a_remote_model():
    with pytest.raises(ValueError):
        require_local_ollama("https://api.openai.com/v1")
    with pytest.raises(ValueError):
        require_qwen("gpt-4o")
    assert require_qwen("qwen2.5") == "qwen2.5:3b"
    assert require_qwen("qwen2.5:3b") == "qwen2.5:3b"
    assert require_local_ollama("http://ollama:11434") == "http://ollama:11434"
    assert require_local_ollama("http://host.docker.internal:11434") == "http://host.docker.internal:11434"
