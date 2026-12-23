import os
from datetime import datetime, timedelta
from enum import StrEnum

ACCEPTED_AFTER = timedelta(seconds=20)
PREPARING_AFTER = timedelta(seconds=60)


class OrderStatus(StrEnum):
    PLACED = "PLACED"
    ACCEPTED = "ACCEPTED"
    PREPARING = "PREPARING"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


CAN_CANCEL = {OrderStatus.PLACED, OrderStatus.ACCEPTED}


def seconds_per_minute() -> float:
    """How long one minute of cooking or travel takes in the simulator. 60 is real time."""
    return float(os.environ.get("SIMULATOR_SECONDS_PER_MINUTE", "5"))


def timeline(
    placed_at: datetime, prep_minutes: int, travel_minutes: int
) -> dict[OrderStatus, datetime]:
    """When an order reaches each status, in order."""
    minute = timedelta(seconds=seconds_per_minute())
    preparing_at = placed_at + PREPARING_AFTER
    leaves_at = preparing_at + prep_minutes * minute
    return {
        OrderStatus.PLACED: placed_at,
        OrderStatus.ACCEPTED: placed_at + ACCEPTED_AFTER,
        OrderStatus.PREPARING: preparing_at,
        OrderStatus.OUT_FOR_DELIVERY: leaves_at,
        OrderStatus.DELIVERED: leaves_at + travel_minutes * minute,
    }


def status_at(
    now: datetime,
    placed_at: datetime,
    prep_minutes: int,
    travel_minutes: int,
    cancelled_at: datetime | None = None,
) -> OrderStatus:
    if cancelled_at:
        return OrderStatus.CANCELLED
    current = OrderStatus.PLACED
    for status, reached_at in timeline(placed_at, prep_minutes, travel_minutes).items():
        if now >= reached_at:
            current = status
    return current
