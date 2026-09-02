from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.routers import cart
from shared.database import create_db_engine, get_session_factory
from shared.health import create_health_router
from shared.logging import setup_logging
from shared.middleware import add_common_middleware
from shared.redis_client import create_redis

logger = setup_logging(settings.SERVICE_NAME, level="DEBUG" if settings.DEBUG else "INFO")


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = create_db_engine(settings.DATABASE_URL, echo=settings.DEBUG)
    app.state.engine = engine
    app.state.session_factory = get_session_factory(engine)
    app.state.redis = await create_redis(settings.REDIS_URL)
    logger.info("%s started", settings.SERVICE_NAME)
    yield
    await app.state.redis.aclose()
    await engine.dispose()


app = FastAPI(title="Cart Service", lifespan=lifespan)
add_common_middleware(app)
app.include_router(create_health_router(settings.SERVICE_NAME))
app.include_router(cart.router)
