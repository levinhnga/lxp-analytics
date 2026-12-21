from api.intelligent.infrastructure.ollama.agent import _ollama_chat_url, coerce_limit
from api.intelligent.infrastructure.ollama.prompt import SYSTEM_PROMPT


def test_tool_limit_accepts_a_schema_object_from_the_small_model():
    assert coerce_limit({"default": 20, "type": "integer"}) == 20
    assert coerce_limit("15") == 15
    assert coerce_limit("nope") == 20


def test_ollama_chat_url_stays_on_the_local_v1_path():
    assert _ollama_chat_url("http://127.0.0.1:11434") == "http://127.0.0.1:11434/v1"
    assert _ollama_chat_url("http://127.0.0.1:11434/v1") == "http://127.0.0.1:11434/v1"


def test_system_prompt_forbids_sensitive_fields():
    lowered = SYSTEM_PROMPT.lower()
    assert "read_dataset" in lowered
    assert "card numbers" in lowered
    assert "source code" in lowered
