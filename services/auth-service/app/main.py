from contextlib import asynccontextmanager
from fastapi import FastAPI
from sqlalchemy import select
from shared.database import create_db_engine, get_session_factory
from shared.health import create_health_router
from shared.logging import setup_logging
from shared.middleware import add_common_middleware
from shared.redis_client import create_redis
from app.config import settings
from app.models import User, UserRole
from app.routers import auth, users
from shared.security import hash_password

logger = setup_logging(settings.SERVICE_NAME)


async def seed_admin(session_factory):
    if not settings.SEED_ADMIN:
        return
    async with session_factory() as db:
        result = await db.execute(select(User).where(User.email == settings.SEED_ADMIN_EMAIL))
        if result.scalars().first():
            return
        db.add(
            User(
                email=settings.SEED_ADMIN_EMAIL,
                password_hash=hash_password(settings.SEED_ADMIN_PASSWORD),
                name="Admin",
                role=UserRole.ADMIN,
            )
        )
        await db.commit()
        logger.info("seeded admin user %s", settings.SEED_ADMIN_EMAIL)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"{settings.SERVICE_NAME} starting up")
    engine = create_db_engine(settings.DATABASE_URL, echo=settings.DEBUG)
    app.state.engine = engine
    app.state.session_factory = get_session_factory(engine)
    app.state.redis = await create_redis(settings.REDIS_URL)
    await seed_admin(app.state.session_factory)
    yield
    await app.state.redis.aclose()
    await engine.dispose()
    logger.info(f"{settings.SERVICE_NAME} shut down")


app = FastAPI(
    title="Auth Service",
    description="Authentication and user management",
    version="1.0.0",
    lifespan=lifespan,
)
add_common_middleware(app)
app.include_router(create_health_router(settings.SERVICE_NAME))
app.include_router(auth.router)
app.include_router(users.router)
