from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from shared.config.settings import Settings
from shared.http.auth import authorize
from shared.metrics import REQUESTS

LOCAL_ORIGINS = ["http://localhost:4200", "http://127.0.0.1:4200"]
TENANT_HEADERS = ["X-Tenant-Id", "X-Api-Key", "Content-Type"]


def add_cors(app: FastAPI, methods: list[str]) -> None:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=LOCAL_ORIGINS,
        allow_methods=methods,
        allow_headers=TENANT_HEADERS,
    )


def add_request_metrics(app: FastAPI, service: str) -> None:
    @app.middleware("http")
    async def observe(request, call_next):
        response = await call_next(request)
        route = request.scope.get("route")
        path = getattr(route, "path", request.url.path)
        REQUESTS.labels(service, request.method, path, str(response.status_code)).inc()
        return response


def tenant_dependency(settings: Settings):
    def require_tenant(
        x_tenant_id: str | None = Header(default=None),
        x_api_key: str | None = Header(default=None),
    ) -> str:
        try:
            return authorize(settings, x_tenant_id, x_api_key)
        except PermissionError as exc:
            raise permission_http_error(str(exc)) from exc

    return require_tenant


def permission_http_error(code: str) -> HTTPException:
    if code == "tenant-required":
        return HTTPException(status_code=400, detail="X-Tenant-Id is required")
    if code == "tenant-invalid":
        return HTTPException(status_code=400, detail="X-Tenant-Id must be a UUID")
    if code in {"key-required", "key-invalid"}:
        return HTTPException(status_code=401, detail="X-Api-Key is not valid")
    return HTTPException(status_code=403, detail="X-Api-Key does not match the tenant")


def metrics_response() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def health_payload(service: str, database: bool, extra: dict | None = None) -> dict:
    payload = {
        "status": "ok" if database else "degraded",
        "database": database,
        "service": service,
    }
    if extra:
        payload.update(extra)
    return payload
