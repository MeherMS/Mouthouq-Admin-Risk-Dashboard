from datetime import datetime, timezone
from decimal import Decimal

import numpy as np

from app.lifecycle.business_calendar import (
    STORE_SCHEDULE,
    holiday_name,
    open_window,
    to_riyadh,
)
from app.lifecycle.events import EventType
from app.lifecycle import generator_config as cfg
from app.lifecycle.generator import build_physical_deal, is_late, transit_days

UTC = timezone.utc

EXPECTED_SEQUENCE = [
    EventType.ORDER_CREATED,
    EventType.PAYMENT_AUTHORIZED,
    EventType.STORE_ACCEPTED,
    EventType.STOCK_CONFIRMED,
    EventType.PACKING_STARTED,
    EventType.PACKED,
    EventType.DISPATCHED,
    EventType.HANDED_TO_CARRIER,
    EventType.IN_TRANSIT,
    EventType.OUT_FOR_DELIVERY,
    EventType.DELIVERY_ATTEMPTED,
    EventType.DELIVERED,
    EventType.DELIVERY_CONFIRMED,
]

# Tuesday 1 Dec 2026, 11:00 Riyadh (08:00 UTC).
CREATED = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)


def make(rng, store_city="Riyadh", customer_city="Riyadh", created=CREATED):
    return build_physical_deal(
        rng,
        customer_id=1,
        store_id=1,
        store_city=store_city,
        customer_city=customer_city,
        created_at_utc=created,
        amount_sar=Decimal("900.00"),
    )


def event(spec, event_type):
    return next(e for e in spec.events if e.event_type == event_type)


def test_event_sequence_is_fixed():
    spec = make(np.random.default_rng(1))
    types = [e.event_type for e in spec.events]
    collapsed = [t for i, t in enumerate(types) if i == 0 or t != types[i - 1]]
    assert collapsed == EXPECTED_SEQUENCE
    
def test_events_are_time_ordered_over_many_deals():
    rng = np.random.default_rng(2)
    for _ in range(500):
        spec = make(rng)
        times = [e.occurred_at_utc for e in spec.events]
        assert times == sorted(times)


def test_dispatch_only_on_sunday_to_thursday_non_holiday():
    rng = np.random.default_rng(3)
    for _ in range(500):
        spec = make(rng, created=CREATED)
        dispatched = to_riyadh(event(spec, EventType.DISPATCHED).occurred_at_utc)
        assert dispatched.weekday() in {6, 0, 1, 2, 3}   # Sun to Thu
        assert holiday_name(dispatched.date()) is None


def test_store_steps_fall_inside_opening_hours():
    rng = np.random.default_rng(4)
    for _ in range(500):
        spec = make(rng)
        for event_type in (EventType.STORE_ACCEPTED, EventType.PACKED):
            t = to_riyadh(event(spec, event_type).occurred_at_utc)
            window = open_window(t.date(), STORE_SCHEDULE)
            assert window is not None, f"{event_type} on a closed day"
            assert window[0] <= t <= window[1], f"{event_type} outside hours"


def test_promise_is_after_order_time():
    rng = np.random.default_rng(5)
    for _ in range(200):
        spec = make(rng)
        assert spec.promised_delivery_at_utc > spec.created_at_utc


def test_transit_days_same_city_vs_cross_city():
    assert transit_days("Riyadh", "Riyadh") == cfg.SAME_CITY_TRANSIT_DAYS
    assert transit_days("Riyadh", "Jeddah") == cfg.CROSS_CITY_TRANSIT_DAYS
    assert transit_days("Riyadh", None) == cfg.CROSS_CITY_TRANSIT_DAYS


def test_same_seed_gives_same_events():
    a = make(np.random.default_rng(7))
    b = make(np.random.default_rng(7))
    assert [(e.event_type, e.occurred_at_utc) for e in a.events] == [
        (e.event_type, e.occurred_at_utc) for e in b.events
    ]


def test_money_and_terms_come_from_config():
    spec = make(np.random.default_rng(8))
    assert spec.grace_period_hours == cfg.GRACE_PERIOD_HOURS
    assert spec.cancel_fee_before_dispatch_pct == Decimal(str(cfg.CANCEL_FEE_BEFORE_DISPATCH_PCT))
    assert spec.cancel_fee_after_dispatch_pct == Decimal(str(cfg.CANCEL_FEE_AFTER_DISPATCH_PCT))
    assert spec.synthetic_scenario == "happy_path"


def test_is_late_is_a_boolean():
    spec = make(np.random.default_rng(9))
    assert isinstance(is_late(spec), bool)