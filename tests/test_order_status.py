from datetime import UTC, datetime, timedelta

import pytest

from backend.order_status import CAN_CANCEL, OrderStatus, status_at, timeline

PLACED_AT = datetime(2026, 1, 1, 12, tzinfo=UTC)


def status_after(seconds, **changes):
    order = {"placed_at": PLACED_AT, "prep_minutes": 12, "travel_minutes": 6} | changes
    return status_at(PLACED_AT + timedelta(seconds=seconds), **order)


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (0, OrderStatus.PLACED),
        (19, OrderStatus.PLACED),
        (20, OrderStatus.ACCEPTED),
        (59, OrderStatus.ACCEPTED),
        (60, OrderStatus.PREPARING),
        (119, OrderStatus.PREPARING),
        (120, OrderStatus.OUT_FOR_DELIVERY),
        (149, OrderStatus.OUT_FOR_DELIVERY),
        (150, OrderStatus.DELIVERED),
        (86400, OrderStatus.DELIVERED),
    ],
)
def test_statuses_follow_the_clock(seconds, expected):
    assert status_after(seconds) == expected


def test_real_time_setting(monkeypatch):
    monkeypatch.setenv("SIMULATOR_SECONDS_PER_MINUTE", "60")
    delivered_at = timeline(PLACED_AT, 12, 6)[OrderStatus.DELIVERED]
    assert delivered_at - PLACED_AT == timedelta(minutes=19)


def test_cancelled_orders_stay_cancelled():
    assert status_after(9999, cancelled_at=PLACED_AT) == OrderStatus.CANCELLED


def test_cancelling_stops_when_cooking_starts():
    assert status_after(59) in CAN_CANCEL
    assert status_after(60) not in CAN_CANCEL
