import pytest
import pytest_asyncio
from sqlalchemy import Column, String, DateTime
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from datetime import datetime
import uuid

from shared.database import Base
from shared.idempotency import already_processed, mark_processed

class DummyProcessedEvent(Base):
    __tablename__ = "dummy_processed_events"
    event_id = Column(String(255), primary_key=True)
    consumer = Column(String(100), primary_key=True)
    processed_at = Column(DateTime, default=datetime.utcnow, nullable=False)

@pytest_asyncio.fixture
async def async_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session
        
    await engine.dispose()

@pytest.mark.asyncio
async def test_idempotency_workflow(async_session):
    event_id = str(uuid.uuid4())
    consumer = "test-consumer"
    
    # 1. Should not be processed initially
    is_processed = await already_processed(async_session, DummyProcessedEvent, event_id, consumer)
    assert is_processed is False
    
    # 2. Mark as processed
    await mark_processed(async_session, DummyProcessedEvent, event_id, consumer)
    await async_session.commit()
    
    # 3. Should now be processed
    is_processed_after = await already_processed(async_session, DummyProcessedEvent, event_id, consumer)
    assert is_processed_after is True
    
    # 4. Different consumer should not see it as processed
    is_processed_other_consumer = await already_processed(async_session, DummyProcessedEvent, event_id, "other-consumer")
    assert is_processed_other_consumer is False
    
    # 5. Different event_id should not be processed
    is_processed_other_event = await already_processed(async_session, DummyProcessedEvent, "other-event", consumer)
    assert is_processed_other_event is False
