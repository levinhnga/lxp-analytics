from __future__ import annotations

import logging
from datetime import datetime

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from simzy_data.auth import authorize
from simzy_data.csvutil import rows_to_csv
from simzy_data.metrics import REQUESTS
from simzy_data.settings import Settings
from simzy_data.webhooks import WebhookRejected, build_event, deliver, new_webhook_id, validate_webhook_url

logger = logging.getLogger("simzy.analytics")


def ping_postgres(dsn: str) -> bool:
    if not dsn:
        return False
    try:
        import psycopg

        with psycopg.connect(dsn, connect_timeout=2) as connection:
            connection.execute("SELECT 1")
        return True
    except Exception as exc:
        logger.warning("database check failed: %s", type(exc).__name__)
        return False


def create_analytics_app(settings: Settings, store, ping, webhooks, sender=None) -> FastAPI:
    app = FastAPI(title="Simzy analytics", docs_url="/docs")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:4200", "http://127.0.0.1:4200"],
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["X-Tenant-Id", "X-Api-Key", "Content-Type"],
    )

    @app.middleware("http")
    async def observe(request, call_next):
        response = await call_next(request)
        route = request.scope.get("route")
        path = getattr(route, "path", request.url.path)
        REQUESTS.labels("analytics", request.method, path, str(response.status_code)).inc()
        return response

    def require_tenant(
        x_tenant_id: str | None = Header(default=None),
        x_api_key: str | None = Header(default=None),
    ) -> str:
        try:
            return authorize(settings, x_tenant_id, x_api_key)
        except PermissionError as exc:
            code = str(exc)
            if code == "tenant-required":
                raise HTTPException(status_code=400, detail="X-Tenant-Id is required") from exc
            if code == "tenant-invalid":
                raise HTTPException(status_code=400, detail="X-Tenant-Id must be a UUID") from exc
            if code in {"key-required", "key-invalid"}:
                raise HTTPException(status_code=401, detail="X-Api-Key is not valid") from exc
            raise HTTPException(status_code=403, detail="X-Api-Key does not match the tenant") from exc

    @app.get("/health")
    def health():
        database = bool(ping())
        return {"status": "ok" if database else "degraded", "database": database, "service": "analytics"}

    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    def reference(value: datetime | None) -> datetime | None:
        return value

    def clamp(limit: int, offset: int) -> tuple[int, int]:
        return max(1, min(limit, 1000)), max(0, offset)

    @app.get("/v1/datasets/learners-by-country")
    def learners(tenant: str = Depends(require_tenant), referenceDate: datetime | None = None):
        return store.learners_by_country(tenant, reference(referenceDate))

    @app.get("/v1/datasets/learners-by-country/export")
    def learners_export(tenant: str = Depends(require_tenant), referenceDate: datetime | None = None):
        payload = store.learners_by_country(tenant, reference(referenceDate))
        return _csv("learners-by-country.csv", payload["countries"])

    @app.get("/v1/datasets/learning-activity")
    def activity(
        tenant: str = Depends(require_tenant),
        referenceDate: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ):
        bounded, start = clamp(limit, offset)
        return store.learning_activity(tenant, reference(referenceDate), bounded, start)

    @app.get("/v1/datasets/learning-activity/export")
    def activity_export(
        tenant: str = Depends(require_tenant),
        referenceDate: datetime | None = None,
        limit: int = Query(default=100000),
    ):
        payload = store.learning_activity(tenant, reference(referenceDate), max(1, min(limit, 100000)), 0)
        return _csv("learning-activity.csv", payload["rows"])

    @app.get("/v1/datasets/subscriptions")
    def subscriptions(tenant: str = Depends(require_tenant), limit: int = 100, offset: int = 0):
        bounded, start = clamp(limit, offset)
        return store.subscriptions(tenant, bounded, start)

    @app.get("/v1/datasets/subscriptions/export")
    def subscriptions_export(tenant: str = Depends(require_tenant), limit: int = Query(default=100000)):
        payload = store.subscriptions(tenant, max(1, min(limit, 100000)), 0)
        return _csv("subscriptions.csv", payload["rows"])

    @app.get("/v1/datasets/campaign-deliveries")
    def deliveries(tenant: str = Depends(require_tenant), limit: int = 100, offset: int = 0):
        bounded, start = clamp(limit, offset)
        return store.campaign_deliveries(tenant, bounded, start)

    @app.get("/v1/datasets/campaign-deliveries/export")
    def deliveries_export(tenant: str = Depends(require_tenant), limit: int = Query(default=100000)):
        payload = store.campaign_deliveries(tenant, max(1, min(limit, 100000)), 0)
        return _csv("campaign-deliveries.csv", payload["rows"])

    @app.get("/v1/webhooks")
    def list_hooks(tenant: str = Depends(require_tenant)):
        return {"webhooks": webhooks.list(tenant)}

    @app.post("/v1/webhooks", status_code=201)
    def create_hook(body: dict, tenant: str = Depends(require_tenant)):
        try:
            url = validate_webhook_url(str(body.get("url", "")))
        except WebhookRejected as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        events = body.get("events") or ["dataset.refreshed"]
        if not isinstance(events, list) or not events:
            raise HTTPException(status_code=400, detail="events must be a list")
        hook = {"id": new_webhook_id(), "tenantId": tenant, "url": url, "events": events}
        webhooks.add(hook)
        return hook

    @app.delete("/v1/webhooks/{hook_id}", status_code=204)
    def delete_hook(hook_id: str, tenant: str = Depends(require_tenant)):
        webhooks.delete(tenant, hook_id)
        return Response(status_code=204)

    @app.post("/internal/webhooks/fanout")
    def fanout(body: dict, x_internal_token: str | None = Header(default=None)):
        if not settings.internal_token:
            raise HTTPException(status_code=404, detail="Not found")
        if not x_internal_token or not _same(x_internal_token, settings.internal_token):
            raise HTTPException(status_code=401, detail="Not authorized")
        event_name = str(body.get("event") or "dataset.refreshed")
        dataset = str(body.get("dataset") or "all")
        sent = 0
        failed = 0
        for tenant_id in body.get("tenants") or []:
            payload = build_event(str(tenant_id), dataset)
            for hook in webhooks.list(str(tenant_id)):
                if event_name not in hook["events"]:
                    continue
                try:
                    deliver(hook["url"], settings.webhook_secret, payload, sender or _post)
                    sent += 1
                except Exception as exc:
                    failed += 1
                    logger.warning("webhook delivery failed: %s", type(exc).__name__)
        return {"sent": sent, "failed": failed}

    return app


def _csv(filename: str, rows: list[dict]) -> Response:
    return Response(
        rows_to_csv(rows),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _same(presented: str, expected: str) -> bool:
    import hmac

    return hmac.compare_digest(presented, expected)


def _post(url: str, body: bytes, headers: dict) -> None:
    import httpx

    response = httpx.post(url, content=body, headers=headers, timeout=5.0, follow_redirects=False)
    response.raise_for_status()


def main() -> None:
    import uvicorn

    settings = Settings.load()
    from simzy_data.webhook_store import PostgresWebhookStore

    app = create_analytics_app(
        settings,
        __dataset_store(settings),
        lambda: ping_postgres(settings.postgres_dsn),
        PostgresWebhookStore(settings.postgres_dsn),
    )
    uvicorn.run(app, host="127.0.0.1", port=8091)


def __dataset_store(settings: Settings):
    from simzy_data.datasets import PostgresDatasetStore

    return PostgresDatasetStore(settings.postgres_dsn)
