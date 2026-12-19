from __future__ import annotations

import logging

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from simzy_data.auth import authorize
from simzy_data.metrics import REQUESTS
from simzy_data.settings import Settings

logger = logging.getLogger("simzy.ai")


def create_ai_app(settings: Settings, answerer, ping) -> FastAPI:
    app = FastAPI(title="Simzy AI", docs_url="/docs")

    @app.middleware("http")
    async def observe(request, call_next):
        response = await call_next(request)
        route = request.scope.get("route")
        path = getattr(route, "path", request.url.path)
        REQUESTS.labels("ai", request.method, path, str(response.status_code)).inc()
        return response

    def require_tenant(
        x_tenant_id: str | None = Header(default=None),
        x_api_key: str | None = Header(default=None),
    ) -> str:
        try:
            return authorize(settings, x_tenant_id, x_api_key)
        except PermissionError as exc:
            code = str(exc)
            if code in {"tenant-required", "tenant-invalid"}:
                status = 400
                detail = "X-Tenant-Id is required" if code == "tenant-required" else "X-Tenant-Id must be a UUID"
            elif code == "key-tenant-mismatch":
                status = 403
                detail = "X-Api-Key does not match the tenant"
            else:
                status = 401
                detail = "X-Api-Key is not valid"
            raise HTTPException(status_code=status, detail=detail) from exc

    @app.get("/health")
    def health():
        database = bool(ping())
        return {
            "status": "ok" if database else "degraded",
            "database": database,
            "service": "ai",
            "model": settings.ollama_model,
            "ollama": settings.ollama_base_url,
        }

    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.post("/v1/ask")
    def ask(body: dict, tenant: str = Depends(require_tenant)):
        question = str(body.get("question") or "").strip()
        if not question:
            raise HTTPException(status_code=400, detail="question is required")
        try:
            answer = answerer(tenant, question)
        except Exception as exc:
            logger.warning("local model request failed: %s", type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail="Ollama is not reachable at http://127.0.0.1:11434",
            ) from exc
        return {"answer": answer}

    return app


def postgres_reader(dsn: str):
    def reader(statement: str, tenant_id: str, limit: int) -> list[dict]:
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(dsn, row_factory=dict_row) as connection:
            with connection.cursor() as cursor:
                cursor.execute(statement, (tenant_id, limit))
                return list(cursor.fetchall())

    return reader


def main() -> None:
    import uvicorn

    from simzy_data.agent import answer_with_ollama

    settings = Settings.load()

    def answerer(tenant_id: str, question: str) -> str:
        return answer_with_ollama(settings, tenant_id, question, postgres_reader(settings.postgres_dsn))

    app = create_ai_app(settings, answerer, lambda: _ping(settings.postgres_dsn))
    uvicorn.run(app, host="127.0.0.1", port=8092)


def _ping(dsn: str) -> bool:
    from simzy_data.analytics_app import ping_postgres

    return ping_postgres(dsn)
