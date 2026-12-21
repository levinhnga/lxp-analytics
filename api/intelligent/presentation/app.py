from __future__ import annotations

import logging

from fastapi import Depends, FastAPI, HTTPException

from shared.config.settings import Settings
from shared.http.web import add_cors, add_request_metrics, health_payload, metrics_response, tenant_dependency

logger = logging.getLogger("simzy.intelligent")


def create_intelligent_app(settings: Settings, answerer, ping, predictor=None, searcher=None) -> FastAPI:
    app = FastAPI(title="Simzy Intelligent", docs_url="/docs")
    add_cors(app, ["GET", "POST"])
    add_request_metrics(app, "intelligent")
    require_tenant = tenant_dependency(settings)

    @app.get("/health")
    def health():
        return health_payload(
            "intelligent",
            bool(ping()),
            {"model": settings.ollama_model, "ollama": settings.ollama_base_url},
        )

    @app.get("/metrics")
    def metrics():
        return metrics_response()

    @app.post("/v1/ask")
    def ask(body: dict, tenant: str = Depends(require_tenant)):
        question = str(body.get("question") or "").strip()
        if not question:
            raise HTTPException(status_code=400, detail="question is required")
        try:
            answer = answerer(tenant, question)
        except Exception as exc:
            logger.warning("analytics answer request failed: %s", type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail="Unable to generate an analytics answer",
            ) from exc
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

    from api.intelligent.application.ask import ask_tenant
    from api.intelligent.infrastructure.documents import search_documents
    from api.intelligent.infrastructure.predict import predict_pass
    from shared.database.health import ping_postgres

    settings = Settings.load()

    def answerer(tenant_id: str, question: str) -> str:
        return ask_tenant(settings, tenant_id, question)

    def predictor(activity_kind: str, runtime_ms: float):
        return predict_pass(settings.models_dir, activity_kind, runtime_ms)

    def searcher(tenant_id: str, embedding, limit: int):
        return search_documents(settings.postgres_dsn, tenant_id, embedding, limit)

    app = create_intelligent_app(
        settings,
        answerer,
        lambda: ping_postgres(settings.postgres_dsn),
        predictor,
        searcher,
    )
    uvicorn.run(app, host=settings.bind_host, port=8092)
