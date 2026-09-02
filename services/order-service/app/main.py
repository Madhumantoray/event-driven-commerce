import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.consumers import handle_downstream_event
from app.models import OutboxEvent
from app.routers import admin, orders
from shared.database import create_db_engine, get_session_factory
from shared.events import TOPICS
from shared.health import create_health_router
from shared.kafka import consume_loop, create_producer, wait_for_kafka
from shared.logging import setup_logging
from shared.middleware import add_common_middleware
from shared.outbox import run_outbox_loop
from shared.redis_client import create_redis

logger = setup_logging(settings.SERVICE_NAME, level="DEBUG" if settings.DEBUG else "INFO")


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = create_db_engine(settings.DATABASE_URL, echo=settings.DEBUG)
    app.state.engine = engine
    app.state.session_factory = get_session_factory(engine)
    app.state.redis = await create_redis(settings.REDIS_URL)
    await wait_for_kafka(settings.KAFKA_BOOTSTRAP_SERVERS)
    producer = await create_producer(settings.KAFKA_BOOTSTRAP_SERVERS)
    app.state.producer = producer
    tasks = [
        asyncio.create_task(run_outbox_loop(app.state.session_factory, OutboxEvent, producer)),
        asyncio.create_task(
            consume_loop(
                settings.KAFKA_BOOTSTRAP_SERVERS,
                TOPICS["payments"],
                "order-service-payments",
                lambda p: handle_downstream_event(app.state.session_factory, p),
                producer=producer,
            )
        ),
        asyncio.create_task(
            consume_loop(
                settings.KAFKA_BOOTSTRAP_SERVERS,
                TOPICS["inventory"],
                "order-service-inventory",
                lambda p: handle_downstream_event(app.state.session_factory, p),
                producer=producer,
            )
        ),
    ]
    logger.info("order-service started")
    yield
    for task in tasks:
        task.cancel()
    await producer.stop()
    await app.state.redis.aclose()
    await engine.dispose()


app = FastAPI(title="Order Service", lifespan=lifespan)
add_common_middleware(app)
app.include_router(create_health_router(settings.SERVICE_NAME))
app.include_router(orders.router)
app.include_router(admin.router)
