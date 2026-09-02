from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse


def create_health_router(service_name: str) -> APIRouter:
    router = APIRouter(tags=["Health"])

    @router.get("/health")
    async def health_check():
        return {"status": "ok", "service": service_name, "version": "1.0.0"}

    @router.get("/ready")
    async def readiness_check(request: Request):
        checks = {}
        status = "ready"
        engine = getattr(request.app.state, "engine", None)
        if engine is not None:
            try:
                from sqlalchemy import text

                async with engine.connect() as conn:
                    await conn.execute(text("SELECT 1"))
                checks["database"] = "connected"
            except Exception:
                checks["database"] = "error"
                status = "unavailable"
        redis = getattr(request.app.state, "redis", None)
        if redis is not None:
            try:
                await redis.ping()
                checks["redis"] = "connected"
            except Exception:
                checks["redis"] = "error"
                status = "unavailable"
        code = 200 if status == "ready" else 503
        return JSONResponse(
            status_code=code,
            content={"status": status, "service": service_name, "checks": checks},
        )

    return router
