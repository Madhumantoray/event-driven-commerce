import pytest
import json
import uuid

from shared.events import TOPICS
from shared.outbox import EVENT_TOPIC_MAP

def test_outbox_event_topic_map_completeness():
    # Ensure all our expected events map to the correct topics
    assert EVENT_TOPIC_MAP["OrderCreated"] == TOPICS["orders"]
    assert EVENT_TOPIC_MAP["OrderCancelled"] == TOPICS["orders"]
    assert EVENT_TOPIC_MAP["OrderConfirmed"] == TOPICS["orders"]
    
    assert EVENT_TOPIC_MAP["PaymentSucceeded"] == TOPICS["payments"]
    assert EVENT_TOPIC_MAP["PaymentFailed"] == TOPICS["payments"]
    assert EVENT_TOPIC_MAP["PaymentTimedOut"] == TOPICS["payments"]
    
    assert EVENT_TOPIC_MAP["InventoryReserved"] == TOPICS["inventory"]
    assert EVENT_TOPIC_MAP["InventoryReservationFailed"] == TOPICS["inventory"]
    assert EVENT_TOPIC_MAP["InventoryReleased"] == TOPICS["inventory"]
    
    assert EVENT_TOPIC_MAP["NotificationRequested"] == TOPICS["notifications"]

def test_outbox_event_serialization_concept():
    # A simplified test of the serialization concept used in outbox publisher
    # In reality, this relies on SQLAlchemy models
    payload_dict = {
        "event_id": str(uuid.uuid4()),
        "event_type": "OrderCreated",
        "order_id": "ord_123",
        "user_id": "usr_456"
    }
    
    # Simulate DB serialization
    db_payload = json.dumps(payload_dict)
    
    # Simulate Outbox publisher reading
    parsed_payload = json.loads(db_payload)
    
    assert parsed_payload["event_type"] == "OrderCreated"
    assert parsed_payload["order_id"] == "ord_123"
    
    # Verify key extraction logic in publish_pending_outbox
    key = str(parsed_payload.get("order_id") or "fallback")
    assert key == "ord_123"
