from shared.config.settings import Settings


def test_from_mapping_keeps_ollama_on_localhost():
    settings = Settings.from_mapping({"OLLAMA_BASE_URL": "http://127.0.0.1:11434"})
    assert settings.ollama_base_url == "http://127.0.0.1:11434"
    assert settings.ollama_model == "qwen2.5:3b"
    assert settings.extract_page_size == 5000
