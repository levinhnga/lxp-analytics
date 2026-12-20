from fastapi.testclient import TestClient

from api.intelligent.presentation.app import create_intelligent_app
from tests.conftest import TENANT


def test_intelligent_answer_stays_on_the_injected_reader(settings):
    def answerer(tenant_id, question):
        assert tenant_id == TENANT
        return "4 active learners"

    app = create_intelligent_app(settings, answerer, lambda: True)
    api = TestClient(app)
    denied = api.post("/v1/ask", json={"question": "How many learners?"})
    assert denied.status_code == 400
    ok = api.post(
        "/v1/ask",
        headers={"X-Tenant-Id": TENANT, "X-Api-Key": "top-secret"},
        json={"question": "How many learners?"},
    )
    assert ok.json()["answer"] == "4 active learners"

    def broken(tenant_id, question):
        raise RuntimeError("sk-live-should-not-leak")

    broken_app = TestClient(create_intelligent_app(settings, broken, lambda: True))
    failed = broken_app.post(
        "/v1/ask",
        headers={"X-Tenant-Id": TENANT, "X-Api-Key": "top-secret"},
        json={"question": "Hi"},
    )
    assert failed.status_code == 503
    assert "sk-live" not in failed.text


def test_prediction_and_document_search_stay_tenant_scoped(settings):
    def predictor(activity_kind, runtime_ms):
        assert activity_kind == "attempt"
        return {"passed": True, "probability": 0.8, "activityKind": activity_kind, "runtimeMs": runtime_ms}

    def searcher(tenant_id, embedding, limit):
        assert tenant_id == TENANT
        return [{"documentId": "course:1", "score": 0.9}]

    app = create_intelligent_app(settings, lambda tenant_id, question: "ok", lambda: True, predictor, searcher)
    api = TestClient(app)
    headers = {"X-Tenant-Id": TENANT, "X-Api-Key": "top-secret"}
    predicted = api.post("/v1/predict", headers=headers, json={"activityKind": "attempt", "runtimeMs": 12})
    assert predicted.json()["passed"] is True
    found = api.post("/v1/documents/search", headers=headers, json={"limit": 5})
    assert found.json()["documents"][0]["documentId"] == "course:1"
    missing = TestClient(create_intelligent_app(settings, lambda tenant_id, question: "ok", lambda: True))
    assert missing.post("/v1/predict", headers=headers, json={"activityKind": "attempt", "runtimeMs": 12}).status_code == 404


def test_intelligent_health_reports_the_local_model(settings):
    api = TestClient(create_intelligent_app(settings, lambda tenant_id, question: "ok", lambda: False))
    response = api.get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "intelligent"
    assert response.json()["model"] == "qwen2.5:3b"
    assert response.json()["ollama"] == "http://127.0.0.1:11434"
    assert 'service="intelligent"' in api.get("/metrics").text
