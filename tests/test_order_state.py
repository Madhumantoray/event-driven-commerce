import pytest

from shared.order_state import can_transition, require_transition


def test_happy_path_transitions():
    assert can_transition("pending", "confirmed")
    assert can_transition("PENDING", "cancelled")
    assert can_transition("confirmed", "shipped")
    assert can_transition("shipped", "delivered")


def test_payment_failed_transitions():
    assert can_transition("pending", "payment_failed")
    assert can_transition("payment_failed", "cancelled")
    assert not can_transition("payment_failed", "confirmed")


def test_terminal_state_blocking():
    # Cancelled and delivered are terminal states
    assert not can_transition("cancelled", "pending")
    assert not can_transition("cancelled", "confirmed")
    assert not can_transition("delivered", "pending")
    assert not can_transition("delivered", "cancelled")


def test_illegal_transition():
    assert not can_transition("cancelled", "confirmed")
    with pytest.raises(ValueError):
        require_transition("delivered", "pending")
