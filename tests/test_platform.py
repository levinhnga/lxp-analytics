from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from api.ai.domain.datasets import read_named_dataset
from api.ai.infrastructure.ollama import coerce_limit
from api.ai.presentation.app import create_ai_app
from api.analytics.domain.csv import rows_to_csv
from api.analytics.domain.payloads import activity_payload, country_payload
from api.analytics.domain.webhooks import build_event, sign_body, validate_webhook_url
from api.analytics.infrastructure.webhook_store import MemoryWebhookStore
from api.analytics.presentation.app import create_analytics_app
from metabase.setup import DASHBOARDS, card_query
from pipeline.extract import ALL_SQL, assert_extract_sql_is_safe, parse_sqlserver
from pipeline.isolation import IsolationError, validate_batch
from pipeline.timezone_location import resolve
from pipeline.transform import Extracted, transform_all
from shared.auth import authorize
from shared.settings import Settings, parse_api_keys, require_local_ollama, require_qwen
from training.train import training_decision
from worker.insights import SUGGESTION, build_insights
from worker.outbox import outbox_jobs, parse_course_completed, parse_judge

TENANT = "9f8b6d2e-1c4a-4f3b-9e7d-0a1b2c3d4e5f"
OTHER = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
USER = "11111111-1111-1111-1111-111111111111"
NOW = datetime(2026, 12, 19, tzinfo=timezone.utc)


def settings():
    return Settings.from_mapping(
        {
            "ANALYTICS_API_KEYS": f"{TENANT}:top-secret",
            "INTERNAL_TOKEN": "internal-token",
            "WEBHOOK_SIGNING_SECRET": "signing-secret",
            "POSTGRES_DSN": "postgresql://simzy_app:local@127.0.0.1:5433/simzy_data",
        }
    )


class Store:
    def learners_by_country(self, tenant_id, reference):
        assert tenant_id == TENANT
        return country_payload([{"region": "Asia", "country": "Vietnam", "user_count": 2}])

    def learning_activity(self, tenant_id, reference, limit, offset):
        return activity_payload(
            [
                {
                    "source_id": "attempt:1",
                    "activity_kind": "attempt",
                    "user_id": USER,
                    "course_id": 4,
                    "lesson_id": 5,
                    "occurred_at": NOW,
                    "passed": True,
                    "runtime_ms": None,
                }
            ]
        )

    def subscriptions(self, tenant_id, limit, offset):
        return {"rows": []}

    def campaign_deliveries(self, tenant_id, limit, offset):
        return {"rows": [{"deliveryId": "recipient:1", "campaignId": 3, "status": "sent", "sentAt": None, "openedAt": None, "clickedAt": None}]}

    def prompt_usage(self, tenant_id):
        return {"totalRequests": 4, "rows": [{"promptSectionId": 2, "requestCount": 4}]}


def client():
    hooks = MemoryWebhookStore()
    calls = []

    def sender(url, body, headers):
        calls.append((url, body, headers))

    app = create_analytics_app(settings(), Store(), lambda: False, hooks, sender)
    return TestClient(app), hooks, calls


def test_missing_tenant_is_rejected():
    api, _, _ = client()
    response = api.get("/v1/datasets/learners-by-country")
    assert response.status_code == 400
    assert response.json()["detail"] == "X-Tenant-Id is required"


def test_country_report_and_csv_are_tenant_scoped():
    api, _, _ = client()
    headers = {"X-Tenant-Id": TENANT, "X-Api-Key": "top-secret"}
    response = api.get("/v1/datasets/learners-by-country", headers=headers)
    assert response.status_code == 200
    assert response.json() == {
        "totalUsers": 2,
        "countries": [{"region": "Asia", "country": "Vietnam", "userCount": 2}],
    }
    exported = api.get("/v1/datasets/learners-by-country/export", headers=headers)
    assert "Vietnam" in exported.text
    assert exported.headers["content-type"].startswith("text/csv")


def test_api_key_must_match_tenant():
    api, _, _ = client()
    response = api.get(
        "/v1/datasets/subscriptions",
        headers={"X-Tenant-Id": OTHER, "X-Api-Key": "top-secret"},
    )
    assert response.status_code == 403


def test_health_does_not_require_a_tenant():
    api, _, _ = client()
    response = api.get("/health")
    assert response.status_code == 200
    assert response.json()["database"] is False


def test_webhook_fanout_signs_the_body_and_omits_people():
    api, hooks, calls = client()
    created = api.post(
        "/v1/webhooks",
        headers={"X-Tenant-Id": TENANT, "X-Api-Key": "top-secret"},
        json={"url": "http://127.0.0.1:9000/hook", "events": ["dataset.refreshed"]},
    )
    assert created.status_code == 201
    fanout = api.post(
        "/internal/webhooks/fanout",
        headers={"X-Internal-Token": "internal-token"},
        json={"event": "dataset.refreshed", "dataset": "all", "tenants": [TENANT]},
    )
    assert fanout.json() == {"sent": 1, "failed": 0}
    url, body, headers = calls[0]
    assert url == "http://127.0.0.1:9000/hook"
    assert b"email" not in body.lower()
    assert headers["X-Simzy-Signature"] == sign_body("signing-secret", headers["X-Simzy-Timestamp"], body)
    assert hooks.list(TENANT)


def test_webhook_metadata_address_is_rejected():
    with pytest.raises(Exception):
        validate_webhook_url("http://169.254.169.254/latest")


def test_ai_answer_stays_on_the_injected_reader():
    def answerer(tenant_id, question):
        assert tenant_id == TENANT
        return "4 active learners"

    app = create_ai_app(settings(), answerer, lambda: True)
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

    broken_app = TestClient(create_ai_app(settings(), broken, lambda: True))
    failed = broken_app.post(
        "/v1/ask",
        headers={"X-Tenant-Id": TENANT, "X-Api-Key": "top-secret"},
        json={"question": "Hi"},
    )
    assert failed.status_code == 503
    assert "sk-live" not in failed.text


def test_prompt_usage_stays_on_section_counts():
    api, _, _ = client()
    response = api.get(
        "/v1/datasets/prompt-usage",
        headers={"X-Tenant-Id": TENANT, "X-Api-Key": "top-secret"},
    )
    assert response.status_code == 200
    assert response.json() == {"totalRequests": 4, "rows": [{"promptSectionId": 2, "requestCount": 4}]}
    assert "email" not in response.text


def test_prediction_and_document_search_stay_tenant_scoped():
    def predictor(activity_kind, runtime_ms):
        assert activity_kind == "attempt"
        return {"passed": True, "probability": 0.8, "activityKind": activity_kind, "runtimeMs": runtime_ms}

    def searcher(tenant_id, embedding, limit):
        assert tenant_id == TENANT
        return [{"documentId": "course:1", "score": 0.9}]

    app = create_ai_app(settings(), lambda tenant_id, question: "ok", lambda: True, predictor, searcher)
    api = TestClient(app)
    headers = {"X-Tenant-Id": TENANT, "X-Api-Key": "top-secret"}
    predicted = api.post("/v1/predict", headers=headers, json={"activityKind": "attempt", "runtimeMs": 12})
    assert predicted.json()["passed"] is True
    found = api.post("/v1/documents/search", headers=headers, json={"limit": 5})
    assert found.json()["documents"][0]["documentId"] == "course:1"
    missing = TestClient(create_ai_app(settings(), lambda tenant_id, question: "ok", lambda: True))
    assert missing.post("/v1/predict", headers=headers, json={"activityKind": "attempt", "runtimeMs": 12}).status_code == 404


def test_tool_limit_accepts_a_schema_object_from_the_small_model():
    assert coerce_limit({"default": 20, "type": "integer"}) == 20
    assert coerce_limit("15") == 15
    assert coerce_limit("nope") == 20


def test_dataset_tool_rejects_unknown_names():
    def reader(statement, tenant_id, limit):
        assert tenant_id == TENANT
        assert "tenant_id" in statement
        return [{"active_learners": 3}]

    assert read_named_dataset(reader, TENANT, "kpi.active_learners", 10) == [{"active_learners": 3}]
    with pytest.raises(PermissionError):
        read_named_dataset(reader, TENANT, "raw.users", 10)


def test_timezone_matches_lxp_rules():
    assert resolve(None) == ("Asia", "Vietnam")
    assert resolve("Asia/Ho_Chi_Minh") == ("Asia", "Vietnam")
    assert resolve("America/New_York") == ("Americas", "United States")
    assert resolve("Australia/Sydney") == ("Oceania", "Australia")


def test_transform_drops_sensitive_fields_and_blocks_cross_tenant_keys():
    extracted = Extracted(
        users=[
            {
                "user_id": USER,
                "tenant_id": TENANT,
                "time_zone": None,
                "is_active": 1,
                "is_deleted": 0,
                "is_anonymous": 0,
                "email": "person@example.com",
                "sourcecode": "print(1)",
            }
        ],
        submissions=[
            {
                "submission_id": 9,
                "tenant_id": TENANT,
                "user_id": USER,
                "result_type": 1,
                "runtime_ms": 12,
                "occurred_at": NOW,
                "sourcecode": "SECRET",
                "output": "hello",
            }
        ],
    )
    frames = transform_all(extracted, NOW)
    assert frames["users"][0]["country"] == "Vietnam"
    assert "email" not in frames["users"][0]
    assert "SECRET" not in str(frames["learning_activity"][0])
    with pytest.raises(IsolationError):
        validate_batch(
            [
                {"user_id": USER, "tenant_id": TENANT},
                {"user_id": USER, "tenant_id": OTHER},
            ],
            ("user_id",),
        )


def test_extract_sql_does_not_select_sensitive_columns():
    for statement in ALL_SQL:
        assert_extract_sql_is_safe(statement)
    parsed = parse_sqlserver("Server=localhost,1433;Database=LXP;User ID=reader;Password=secret")
    assert parsed["database"] == "LXP"
    assert parsed["user"] == "reader"


def test_outbox_waits_for_the_first_batch():
    row = {
        "id": 4,
        "tenant_id": TENANT,
        "event_type": "course_completed",
        "aggregate_type": "UserCourseCompletion",
        "aggregate_id": f"{USER}|10",
    }
    assert outbox_jobs([row], False) == []
    job = outbox_jobs([row], True)[0]
    assert parse_course_completed(job["aggregate_id"]) == (USER, 10)
    assert parse_judge(f"{USER}|15|2026-12-19T00:00:00.0000000Z") == (USER, 15)


def test_insight_thresholds_are_suggestions():
    insights = build_insights(
        activity=[{"tenant_id": TENANT, "user_id": USER, "occurred_at": NOW - timedelta(days=20)}],
        enrollments=[{"tenant_id": TENANT, "user_id": USER, "course_id": 1}],
        completions=[],
        subscriptions=[
            {
                "tenant_id": TENANT,
                "is_paid": True,
                "is_active": True,
                "cancelled_at": None,
                "end_date": NOW + timedelta(days=3),
            }
        ],
        now=NOW,
        cutoff=0.4,
        inactivity_days=14,
        ending_days=7,
    )
    keys = {row["insight_key"] for row in insights}
    assert keys == {"inactive_learners", "completion_below_cutoff", "subscription_ending"}
    assert all(SUGGESTION in row["body"] for row in insights)


def test_model_training_skips_until_labels_are_stable():
    assert training_decision([{"passed": True, "runtime_ms": 1}]) == "skip"
    rows = [{"passed": index % 2 == 0, "runtime_ms": index, "activity_kind": "attempt"} for index in range(60)]
    assert training_decision(rows) == "train"


def test_ollama_settings_reject_a_remote_model():
    with pytest.raises(ValueError):
        require_local_ollama("https://api.openai.com/v1")
    with pytest.raises(ValueError):
        require_qwen("gpt-4o")
    assert require_qwen("qwen2.5") == "qwen2.5:3b"
    assert require_qwen("qwen2.5:3b") == "qwen2.5:3b"
    assert parse_api_keys(f"{TENANT}:abc") == {"abc": str(UUID(TENANT))}


def test_csv_neutralizes_formulas():
    assert rows_to_csv([{"name": "=cmd"}]).splitlines()[1] == "'=cmd"


def test_metabase_cards_read_tenant_views_only():
    for spec in DASHBOARDS:
        query = card_query(1, spec["name"], spec["sql"].format(view="learners_by_country__simzy_9f8b6d2e"))
        statement = query["dataset_query"]["native"]["query"].lower()
        assert "metabase." in statement
        assert "email" not in statement
        assert "prompt" not in statement or "prompt_section" in statement


def test_platform_files_stay_local():
    root = __import__("pathlib").Path(__file__).parents[1]
    assert not (root / "docker-compose.yml").exists()
    script = (root / "scripts" / "host" / "up.sh").read_text().lower()
    for banned in ("openai", "azure", "metabase cloud", "grafana.net", "dbt cloud", "langfuse.com", "docker"):
        assert banned not in script
    assert "5433" in script
    assert "valkey-server" in script
    assert "loki" in script
    assert "promtail" in script
    dashboard = (root / "observability" / "grafana" / "dashboards" / "platform.json").read_text()
    assert "Analytics logs" in dashboard
    assert '"uid": "loki"' in dashboard
    airflow = (root / "scripts" / "airflow" / "airflow_up.sh").read_text().lower()
    for banned in ("docker", "openai", "langfuse.com"):
        assert banned not in airflow
    assert "sequentialexecutor" in airflow
    assert "127.0.0.1" in airflow
    assert 'path="$venv/bin:$path"' in airflow
    dag = (root / "airflow" / "dags" / "lxp_warehouse_batch.py").read_text()
    assert "lxp_warehouse_batch" in dag
    assert "worker batch" in dag
    assert "0 2 * * *" in dag
    ignore = (root / "airflow" / "dags" / ".airflowignore").read_text()
    assert r"^\._" in ignore
    assert "._*" not in ignore
    bootstrap = (root / "scripts" / "host" / "bootstrap_host.sh").read_text()
    assert "METABASE_ADMIN_EMAIL=admin@simzy.local" in bootstrap
    assert ".lxp-analytics" in bootstrap
    assert ".simzy-data" not in bootstrap
    sql = (root / "sql" / "01-platform.sql").read_text()
    assert "assert_tenant_isolation" in sql
    assert "metabase_reader" in sql
