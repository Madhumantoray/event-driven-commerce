import pytest

from shared.inventory_rules import (
    InsufficientStockError,
    InvalidReservationError,
    apply_confirm,
    apply_release,
    apply_reserve,
    can_reserve,
)


def test_reserve_success():
    available, reserved = apply_reserve(3, 0, 2)
    assert available == 1
    assert reserved == 2


def test_reserve_prevents_negative_stock():
    with pytest.raises(InsufficientStockError):
        apply_reserve(3, 0, 4)
    assert can_reserve(3, 2)
    assert not can_reserve(1, 2)


def test_concurrent_style_final_unit():
    available, reserved = 3, 0
    available, reserved = apply_reserve(available, reserved, 2)
    with pytest.raises(InsufficientStockError):
        apply_reserve(available, reserved, 2)
    assert available == 1
    assert reserved == 2


def test_release_is_idempotent_for_valid_qty():
    available, reserved = apply_reserve(5, 0, 2)
    available, reserved = apply_release(available, reserved, 2)
    assert available == 5
    assert reserved == 0
    with pytest.raises(InvalidReservationError):
        apply_release(available, reserved, 2)


def test_confirm_deducts_reserved_only():
    available, reserved = apply_reserve(5, 0, 2)
    reserved = apply_confirm(reserved, 2)
    assert available == 3
    assert reserved == 0


def test_concurrent_final_stock_scenario():
    # User A and User B both try to reserve 2 units when only 3 are available
    available = 3
    reserved = 0
    
    # User A arrives first and succeeds
    available, reserved = apply_reserve(available, reserved, 2)
    assert available == 1
    assert reserved == 2
    
    # User B arrives right after and fails
    with pytest.raises(InsufficientStockError):
        apply_reserve(available, reserved, 2)
        
    # State remains consistent
    assert available == 1
    assert reserved == 2
