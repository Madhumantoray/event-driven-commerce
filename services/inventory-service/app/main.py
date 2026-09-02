import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.consumers import handle_event
from app.models import OutboxEvent
from app.routers import inventory
from shared.database import create_db_engine, get_session_factory
from shared.events import TOPICS
from shared.health import create_health_router
from shared.kafka import consume_loop, create_producer, wait_for_kafka
from shared.logging import setup_logging
from shared.middleware import add_common_middleware
from shared.outbox import run_outbox_loop

logger = setup_logging(settings.SERVICE_NAME)


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = create_db_engine(settings.DATABASE_URL, echo=settings.DEBUG)
    app.state.engine = engine
    app.state.session_factory = get_session_factory(engine)
    await wait_for_kafka(settings.KAFKA_BOOTSTRAP_SERVERS)
    producer = await create_producer(settings.KAFKA_BOOTSTRAP_SERVERS)
    app.state.producer = producer
    handler = lambda p: handle_event(app.state.session_factory, p)
    tasks = [
        asyncio.create_task(run_outbox_loop(app.state.session_factory, OutboxEvent, producer)),
        asyncio.create_task(
            consume_loop(
                settings.KAFKA_BOOTSTRAP_SERVERS,
                TOPICS["orders"],
                "inventory-service-orders",
                handler,
                producer=producer,
            )
        ),
        asyncio.create_task(
            consume_loop(
                settings.KAFKA_BOOTSTRAP_SERVERS,
                TOPICS["payments"],
                "inventory-service-payments",
                handler,
                producer=producer,
            )
        ),
    ]
    logger.info("inventory-service started")
    yield
    for task in tasks:
        task.cancel()
    await producer.stop()
    await engine.dispose()


app = FastAPI(title="Inventory Service", lifespan=lifespan)
add_common_middleware(app)
app.include_router(create_health_router(settings.SERVICE_NAME))
app.include_router(inventory.router)
