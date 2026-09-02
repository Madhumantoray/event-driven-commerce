from shared.events import OrderCreatedEvent, TOPICS


def test_event_envelope_fields():
    event = OrderCreatedEvent(order_id="o1", user_id="u1", total_amount=10.5)
    data = event.model_dump()
    assert data["event_type"] == "OrderCreated"
    assert data["event_id"]
    assert data["correlation_id"]
    assert TOPICS["dlq"] == "dead-letter-queue"
