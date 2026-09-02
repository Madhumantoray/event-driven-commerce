ALLOWED_TRANSITIONS = {
    "pending": {"confirmed", "payment_failed", "cancelled"},
    "confirmed": {"cancelled", "shipped"},
    "payment_failed": {"cancelled"},
    "cancelled": set(),
    "shipped": {"delivered"},
    "delivered": set(),
}


def normalize_status(status: str) -> str:
    return str(status).split(".")[-1].lower()


def can_transition(current: str, target: str) -> bool:
    return normalize_status(target) in ALLOWED_TRANSITIONS.get(normalize_status(current), set())


def require_transition(current: str, target: str) -> None:
    if not can_transition(current, target):
        raise ValueError(f"Illegal order transition {current} -> {target}")
