from __future__ import annotations

import hmac
from datetime import datetime

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response

from api.analytics.application.webhooks import fanout_webhooks, register_webhook
from api.analytics.domain.webhooks import WebhookRejected
from api.analytics.presentation.csv_response import csv_response
from api.analytics.presentation.sender import post_webhook
from shared.config.settings import Settings
from shared.http.web import add_cors, add_request_metrics, health_payload, metrics_response, tenant_dependency


def create_analytics_app(settings: Settings, store, ping, webhooks, sender=None) -> FastAPI:
    app = FastAPI(title="Simzy analytics", docs_url="/docs")
    add_cors(app, ["GET", "POST", "DELETE"])
    add_request_metrics(app, "analytics")
    require_tenant = tenant_dependency(settings)

    @app.get("/health")
    def health():
        return health_payload("analytics", bool(ping()))

    @app.get("/metrics")
    def metrics():
        return metrics_response()

    def clamp(limit: int, offset: int) -> tuple[int, int]:
        return max(1, min(limit, 1000)), max(0, offset)

    @app.get("/v1/datasets/learners-by-country")
    def learners(tenant: str = Depends(require_tenant), referenceDate: datetime | None = None):
        return store.learners_by_country(tenant, referenceDate)

    @app.get("/v1/datasets/learners-by-country/export")
    def learners_export(tenant: str = Depends(require_tenant), referenceDate: datetime | None = None):
        payload = store.learners_by_country(tenant, referenceDate)
        return csv_response("learners-by-country.csv", payload["countries"])

    @app.get("/v1/datasets/learning-activity")
    def activity(
        tenant: str = Depends(require_tenant),
        referenceDate: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ):
        bounded, start = clamp(limit, offset)
        return store.learning_activity(tenant, referenceDate, bounded, start)

    @app.get("/v1/datasets/learning-activity/export")
    def activity_export(
        tenant: str = Depends(require_tenant),
        referenceDate: datetime | None = None,
        limit: int = Query(default=100000),
    ):
        payload = store.learning_activity(tenant, referenceDate, max(1, min(limit, 100000)), 0)
        return csv_response("learning-activity.csv", payload["rows"])

    @app.get("/v1/datasets/subscriptions")
    def subscriptions(tenant: str = Depends(require_tenant), limit: int = 100, offset: int = 0):
        bounded, start = clamp(limit, offset)
        return store.subscriptions(tenant, bounded, start)

    @app.get("/v1/datasets/subscriptions/export")
    def subscriptions_export(tenant: str = Depends(require_tenant), limit: int = Query(default=100000)):
        payload = store.subscriptions(tenant, max(1, min(limit, 100000)), 0)
        return csv_response("subscriptions.csv", payload["rows"])

    @app.get("/v1/datasets/campaign-deliveries")
    def deliveries(tenant: str = Depends(require_tenant), limit: int = 100, offset: int = 0):
        bounded, start = clamp(limit, offset)
        return store.campaign_deliveries(tenant, bounded, start)

    @app.get("/v1/datasets/campaign-deliveries/export")
    def deliveries_export(tenant: str = Depends(require_tenant), limit: int = Query(default=100000)):
        payload = store.campaign_deliveries(tenant, max(1, min(limit, 100000)), 0)
        return csv_response("campaign-deliveries.csv", payload["rows"])

    @app.get("/v1/datasets/prompt-usage")
    def prompt_usage(tenant: str = Depends(require_tenant)):
        return store.prompt_usage(tenant)

    @app.get("/v1/datasets/prompt-usage/export")
    def prompt_usage_export(tenant: str = Depends(require_tenant)):
        payload = store.prompt_usage(tenant)
        return csv_response("prompt-usage.csv", payload["rows"])

    @app.get("/v1/webhooks")
    def list_hooks(tenant: str = Depends(require_tenant)):
        return {"webhooks": webhooks.list(tenant)}

    @app.post("/v1/webhooks", status_code=201)
    def create_hook(body: dict, tenant: str = Depends(require_tenant)):
        try:
            return register_webhook(
                webhooks,
                tenant,
                str(body.get("url", "")),
                body.get("events") or ["dataset.refreshed"],
            )
        except WebhookRejected as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/v1/webhooks/{hook_id}", status_code=204)
    def delete_hook(hook_id: str, tenant: str = Depends(require_tenant)):
        webhooks.delete(tenant, hook_id)
        return Response(status_code=204)

    @app.post("/internal/webhooks/fanout")
    def fanout(body: dict, x_internal_token: str | None = Header(default=None)):
        if not settings.internal_token:
            raise HTTPException(status_code=404, detail="Not found")
        if not x_internal_token or not hmac.compare_digest(x_internal_token, settings.internal_token):
            raise HTTPException(status_code=401, detail="Not authorized")
        return fanout_webhooks(webhooks, settings.webhook_secret, body, sender or post_webhook)

    return app


def main() -> None:
    import uvicorn

    from api.analytics.infrastructure.datasets import PostgresDatasetStore
    from api.analytics.infrastructure.webhook_store import PostgresWebhookStore
    from shared.database.health import ping_postgres

    settings = Settings.load()
    app = create_analytics_app(
        settings,
        PostgresDatasetStore(settings.postgres_dsn),
        lambda: ping_postgres(settings.postgres_dsn),
        PostgresWebhookStore(settings.postgres_dsn),
    )
    uvicorn.run(app, host=settings.bind_host, port=8091)
