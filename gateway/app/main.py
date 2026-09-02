from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from shared.health import create_health_router
from shared.logging import get_correlation_id
from shared.middleware import add_common_middleware

ROUTES = [
    ("/auth", "http://auth-service:8000"),
    ("/users", "http://auth-service:8000"),
    ("/products", "http://product-service:8000"),
    ("/categories", "http://product-service:8000"),
    ("/cart", "http://cart-service:8000"),
    ("/orders", "http://order-service:8000"),
    ("/inventory", "http://inventory-service:8000"),
    ("/notifications", "http://notification-service:8000"),
    ("/admin/events", "http://order-service:8000"),
    ("/admin/inventory", "http://inventory-service:8000"),
    ("/admin/dlq", "http://notification-service:8000"),
]


def _target(path: str) -> str | None:
    for prefix, base in ROUTES:
        if path == prefix or path.startswith(prefix + "/"):
            return base
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.client = httpx.AsyncClient(timeout=30.0)
    yield
    await app.state.client.aclose()


app = FastAPI(title="API Gateway", lifespan=lifespan)
add_common_middleware(app)
app.include_router(create_health_router("api-gateway"))


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def proxy(path: str, request: Request):
    full_path = "/" + path
    base = _target(full_path)
    if base is None:
        return JSONResponse({"detail": "Unknown route"}, status_code=404)
    url = f"{base}{full_path}"
    if request.url.query:
        url = f"{url}?{request.url.query}"
    headers = {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in {"host", "content-length"}
    }
    headers["X-Correlation-ID"] = request.headers.get("X-Correlation-ID") or get_correlation_id()
    body = await request.body()
    try:
        upstream = await request.app.state.client.request(
            request.method,
            url,
            headers=headers,
            content=body,
        )
    except httpx.RequestError as exc:
        return JSONResponse({"detail": f"Upstream unavailable: {exc}"}, status_code=502)
    excluded = {"content-encoding", "content-length", "transfer-encoding"}
    response_headers = {k: v for k, v in upstream.headers.items() if k.lower() not in excluded}
    return Response(content=upstream.content, status_code=upstream.status_code, headers=response_headers)
