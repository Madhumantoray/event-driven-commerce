class InsufficientStockError(Exception):
    pass


class InvalidReservationError(Exception):
    pass


def can_reserve(available: int, quantity: int) -> bool:
    return quantity > 0 and available >= quantity


def apply_reserve(available: int, reserved: int, quantity: int) -> tuple[int, int]:
    if not can_reserve(available, quantity):
        raise InsufficientStockError(
            f"Cannot reserve {quantity}; available={available}"
        )
    return available - quantity, reserved + quantity


def apply_release(available: int, reserved: int, quantity: int) -> tuple[int, int]:
    if quantity < 0 or reserved < quantity:
        raise InvalidReservationError("Release quantity exceeds reserved stock")
    return available + quantity, reserved - quantity


def apply_confirm(reserved: int, quantity: int) -> int:
    if quantity < 0 or reserved < quantity:
        raise InvalidReservationError("Confirm quantity exceeds reserved stock")
    return reserved - quantity
