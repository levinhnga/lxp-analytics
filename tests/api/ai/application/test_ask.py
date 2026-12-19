from api.ai.application.ask import ask_tenant
from tests.conftest import TENANT


def test_ask_tenant_passes_the_postgres_reader(monkeypatch, settings):
    seen = {}

    def fake_answer(loaded, tenant_id, question, reader):
        seen["tenant"] = tenant_id
        seen["question"] = question
        seen["reader"] = reader
        return "4 active learners"

    monkeypatch.setattr("api.ai.application.ask.answer_with_ollama", fake_answer)
    monkeypatch.setattr("api.ai.application.ask.postgres_reader", lambda dsn: "reader")
    assert ask_tenant(settings, TENANT, "How many learners?") == "4 active learners"
    assert seen == {"tenant": TENANT, "question": "How many learners?", "reader": "reader"}
