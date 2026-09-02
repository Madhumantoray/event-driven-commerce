import uuid
import enum
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, Enum as SQLEnum, Index, Integer
from sqlalchemy.dialects.postgresql import UUID
from shared.database import Base

class NotificationType(str, enum.Enum):
    EMAIL = "email"
    SMS = "sms"
    IN_APP = "in_app"

class NotificationStatus(str, enum.Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"

class Notification(Base):
    __tablename__ = "notifications"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    type = Column(SQLEnum(NotificationType), nullable=False)
    message = Column(Text, nullable=False)
    status = Column(SQLEnum(NotificationStatus), default=NotificationStatus.PENDING, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    sent_at = Column(DateTime, nullable=True)
    
    __table_args__ = (Index('ix_notifications_user_status', 'user_id', 'status'),)

class ProcessedEvent(Base):
    __tablename__ = "processed_events"
    event_id = Column(String(255), primary_key=True)
    consumer = Column(String(100), primary_key=True)
    processed_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class DeadLetterRecord(Base):
    __tablename__ = "dead_letter_events"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    original_topic = Column(String(100), nullable=False)
    event_type = Column(String(100), nullable=False)
    error_message = Column(Text, nullable=False)
    payload = Column(Text, nullable=False)
    correlation_id = Column(String(64), nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    failed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
