from enum import StrEnum, auto


class OrderStatus(StrEnum):
    DRAFT = auto()
    PENDING_PAYMENT = auto()
    PAID = auto()
    FULFILLED = auto()
    CANCELLED = auto()
