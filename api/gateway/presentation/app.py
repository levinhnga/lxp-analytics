from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.gateway.application.models import Target
from api.gateway.application.service import GatewayService
from api.gateway.domain.datasets import DATASETS
from api.gateway.domain.errors import (
    AccessDenied,
    GatewayError,
    IdentityUnavailable,
    InvalidTenant,
    InvalidToken,
    MissingToken,
    TenantMismatch,
    TenantNotConfigured,
    UpstreamTimeout,
    UpstreamUnavailable,
)
from shared.http.web import LOCAL_ORIGINS

ERRORS = {
    MissingToken: (401, "Bearer token is required"),
    InvalidToken: (401, "Invalid bearer token"),
    AccessDenied: (403, "Analytics access denied"),
    InvalidTenant: (400, "X-Tenant-Id must be a UUID"),
    TenantMismatch: (403, "Selected tenant does not match your account"),
    TenantNotConfigured: (403, "Analytics is not configured for your tenant"),
    IdentityUnavailable: (503, "LXP identity database is unavailable"),
    UpstreamTimeout: (504, "Upstream service timed out"),
    UpstreamUnavailable: (502, "Upstream service is unavailable"),
}


def create_gateway_app(service: GatewayService, allowed_origins: list[str] | None = None) -> FastAPI:
    app = FastAPI(title="Simzy Analytics Gateway")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=LOCAL_ORIGINS if allowed_origins is None else allowed_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "X-Tenant-Id", "Content-Type"],
    )

    @app.exception_handler(GatewayError)
    async def gateway_error(request: Request, exc: GatewayError) -> JSONResponse:
        status, detail = ERRORS[type(exc)]
        return JSONResponse(status_code=status, content={"detail": detail})

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "analytics-gateway"}

    async def forward(
        request: Request,
        target: Target,
        authorization: str | None,
        selected_tenant: str | None,
    ) -> Response:
        result = await service.forward(
            target=target,
            method=request.method,
            path=request.url.path,
            query=list(request.query_params.multi_items()),
            body=request.body,
            content_type=request.headers.get("content-type"),
            authorization=authorization,
            selected_tenant=selected_tenant,
        )
        return Response(content=result.content, status_code=result.status_code, headers=result.headers)

    @app.get("/v1/datasets/{dataset}")
    @app.get("/v1/datasets/{dataset}/export")
    async def dataset(
        dataset: str,
        request: Request,
        authorization: str | None = Header(default=None),
        x_tenant_id: str | None = Header(default=None),
    ):
        if dataset not in DATASETS:
            raise HTTPException(status_code=404, detail="Dataset not found")
        return await forward(request, "analytics", authorization, x_tenant_id)

    @app.post("/v1/ask")
    @app.post("/v1/predict")
    @app.post("/v1/documents/search")
    async def intelligent(
        request: Request,
        authorization: str | None = Header(default=None),
        x_tenant_id: str | None = Header(default=None),
    ):
        return await forward(request, "intelligent", authorization, x_tenant_id)

    return app
