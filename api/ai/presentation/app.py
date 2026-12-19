from __future__ import annotations

import logging

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from api.ai.infrastructure.langfuse import trace_answer
from shared.auth import authorize
from shared.metrics import REQUESTS
from shared.settings import Settings

logger = logging.getLogger("simzy.ai")


def create_ai_app(settings: Settings, answerer, ping, predictor=None, searcher=None) -> FastAPI:
    app = FastAPI(title="Simzy AI", docs_url="/docs")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:4200", "http://127.0.0.1:4200"],
        allow_methods=["GET", "POST"],
        allow_headers=["X-Tenant-Id", "X-Api-Key", "Content-Type"],
    )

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
        trace_answer(settings, tenant, question, str(answer))
        return {"answer": answer}

    @app.post("/v1/predict")
    def predict(body: dict, tenant: str = Depends(require_tenant)):
        if predictor is None:
            raise HTTPException(status_code=404, detail="No local model is available")
        try:
            runtime_ms = float(body.get("runtimeMs"))
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail="runtimeMs is required") from exc
        result = predictor(str(body.get("activityKind") or ""), runtime_ms)
        if result is None:
            raise HTTPException(status_code=404, detail="No local model is available")
        result["tenantId"] = tenant
        return result

    @app.post("/v1/documents/search")
    def search(body: dict, tenant: str = Depends(require_tenant)):
        if searcher is None:
            return {"documents": []}
        embedding = body.get("embedding")
        if embedding is not None and not isinstance(embedding, list):
            raise HTTPException(status_code=400, detail="embedding must be a list")
        limit = body.get("limit") or 10
        return {"documents": searcher(tenant, embedding, limit)}

    return app


def main() -> None:
    import uvicorn

    from api.ai.application.ask import ask_tenant
    from api.ai.infrastructure.documents import search_documents
    from api.ai.infrastructure.predict import predict_pass
    from shared.health import ping_postgres

    settings = Settings.load()

    def answerer(tenant_id: str, question: str) -> str:
        return ask_tenant(settings, tenant_id, question)

    def predictor(activity_kind: str, runtime_ms: float):
        return predict_pass(settings.models_dir, activity_kind, runtime_ms)

    def searcher(tenant_id: str, embedding, limit: int):
        return search_documents(settings.postgres_dsn, tenant_id, embedding, limit)

    app = create_ai_app(
        settings,
        answerer,
        lambda: ping_postgres(settings.postgres_dsn),
        predictor,
        searcher,
    )
    uvicorn.run(app, host="127.0.0.1", port=8092)
