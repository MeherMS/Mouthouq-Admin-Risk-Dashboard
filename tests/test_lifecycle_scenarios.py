from datetime import datetime, timedelta, timezone
from decimal import Decimal

import numpy as np
import pytest

from app.lifecycle import generator_config as cfg
from app.lifecycle.business_calendar import STORE_SCHEDULE, business_minutes_between
from app.lifecycle.events import EventType as E
from app.lifecycle.generator import _BUILDERS, build_physical_deal, is_late
from app.lifecycle.models import ActorType
from app.lifecycle.business_calendar import CARRIER_SCHEDULE, business_minutes_between
from app.lifecycle.detector import CARRIER_MOVES, DELIVERY_STUCK_MIN
from app.lifecycle.business_calendar import (
    CARRIER_SCHEDULE,
    STORE_SCHEDULE,
    business_minutes_between,
    open_window,
    to_riyadh,
)
from app.lifecycle.models import ActorType

UTC = timezone.utc
# Tuesday 1 Dec 2026, 11:00 Riyadh.
CREATED = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)
AMOUNT = Decimal("1000.00")


def make(scenario, seed=1, amount=AMOUNT):
    return build_physical_deal(
        np.random.default_rng(seed),
        customer_id=1,
        store_id=1,
        store_city="Riyadh",
        customer_city="Jeddah",
        created_at_utc=CREATED,
        amount_sar=amount,
        scenario=scenario,
    )


def first(spec, event_type):
    return next(e for e in spec.events if e.event_type == event_type)


def has(spec, event_type):
    return any(e.event_type == event_type for e in spec.events)


def in_transit_events(spec):
    return [e for e in spec.events if e.event_type == E.IN_TRANSIT]


def carrier_delivered(spec):
    return any(e.event_type == E.DELIVERED and e.actor == ActorType.CARRIER
               for e in spec.events)


def test_registry_matches_weights():
    assert set(_BUILDERS) == set(cfg.SCENARIO_WEIGHTS)


@pytest.mark.parametrize("scenario", sorted(cfg.SCENARIO_WEIGHTS))
def test_every_scenario_is_time_ordered_and_labelled(scenario):
    rng = np.random.default_rng(10)
    for _ in range(100):
        spec = build_physical_deal(
            rng, customer_id=1, store_id=1, store_city="Riyadh",
            customer_city="Jeddah", created_at_utc=CREATED,
            amount_sar=AMOUNT, scenario=scenario,
        )
        times = [e.occurred_at_utc for e in spec.events]
        assert times == sorted(times)
        assert spec.synthetic_scenario == scenario
        assert spec.closed_at_utc == times[-1]


# ---- Late rates ----

def test_happy_path_late_rate_stays_in_band_across_creation_times():
    # Sample creation times across 300 days and all hours, so the test covers
    # the population rather than one timestamp. The band guards against drift
    # when the promise changes; it is not a target.
    rng = np.random.default_rng(99)
    origin = datetime(2026, 1, 1, tzinfo=UTC)
    late = 0
    n = 600
    for i in range(n):
        created = origin + timedelta(hours=float(rng.uniform(0, 24 * 300)))
        spec = build_physical_deal(
            np.random.default_rng(i),
            customer_id=1,
            store_id=1,
            store_city="Riyadh",
            customer_city="Jeddah",
            created_at_utc=created,
            amount_sar=AMOUNT,
            scenario="happy_path",
        )
        late += is_late(spec)
    rate = late / n
    assert 0.03 <= rate <= 0.12, f"happy-path late rate {rate:.1%} outside 3% to 12%"

def test_delivery_delay_is_late_most_of_the_time():
    late = sum(is_late(make("delivery_delay", s)) for s in range(200))
    assert late >= 180


def test_store_delay_is_late_most_of_the_time():
    late = sum(is_late(make("store_delay", s)) for s in range(200))
    assert late >= 120


def test_store_delay_pushes_acceptance_past_two_business_hours():
    minutes = []
    for seed in range(200):
        spec = make("store_delay", seed)
        accepted = first(spec, E.STORE_ACCEPTED).occurred_at_utc
        minutes.append(business_minutes_between(CREATED, accepted, STORE_SCHEDULE))
    assert np.median(minutes) > 120


# ---- ETA signal (early detection) ----

def test_happy_path_has_carrier_scans():
    assert len(in_transit_events(make("happy_path"))) >= 2


def test_initial_eta_is_an_estimate_not_the_true_arrival():
    # The ETA at handover must not know about the delay.
    for seed in range(50):
        spec = make("delivery_delay", seed)
        initial = datetime.fromisoformat(in_transit_events(spec)[0].payload["eta_utc"])
        arrival = first(spec, E.DELIVERY_ATTEMPTED).occurred_at_utc
        assert initial < arrival

def test_delay_revises_eta_upward_before_arrival():
    for seed in range(50):
        spec = make("delivery_delay", seed)
        events = in_transit_events(spec)
        revision = next(e for e in events if e.payload.get("eta_revision") is True)
        initial_eta = datetime.fromisoformat(events[0].payload["eta_utc"])
        revised_eta = datetime.fromisoformat(revision.payload["eta_utc"])
        arrival = first(spec, E.DELIVERY_ATTEMPTED).occurred_at_utc
        assert revised_eta > initial_eta
        assert revision.occurred_at_utc < arrival

def test_normal_deliveries_have_no_eta_revision():
    spec = make("happy_path")
    assert all("eta_revision" not in (e.payload or {}) for e in in_transit_events(spec))


# ---- Cancellations ----

def test_cancel_before_dispatch_has_no_dispatch_and_correct_money():
    spec = make("cancel_before_dispatch")
    assert has(spec, E.CANCELLED_BEFORE_DISPATCH)
    assert not has(spec, E.DISPATCHED)
    fee = Decimal(first(spec, E.FEE_CHARGED).payload["amount_sar"])
    refund = Decimal(first(spec, E.REFUND_COMPLETED).payload["amount_sar"])
    assert fee == Decimal("50.00")          # 5% of 1000
    assert fee + refund == AMOUNT


def test_cancel_abuse_uses_the_before_dispatch_fee():
    for seed in range(50):
        spec = make("cancel_abuse", seed)
        assert has(spec, E.CANCELLED_BEFORE_DISPATCH)
        assert not has(spec, E.DISPATCHED)
        assert Decimal(first(spec, E.FEE_CHARGED).payload["amount_sar"]) == Decimal("50.00")


def test_cancel_after_dispatch_is_returned_with_rf03_refund():
    spec = make("cancel_after_dispatch")
    assert has(spec, E.DISPATCHED) and has(spec, E.CANCELLED_AFTER_DISPATCH)
    assert has(spec, E.RETURNED_TO_STORE)
    fee = Decimal(first(spec, E.FEE_CHARGED).payload["amount_sar"])
    refund_event = first(spec, E.REFUND_COMPLETED)
    assert fee == Decimal("150.00")         # 15% of 1000
    assert Decimal(refund_event.payload["amount_sar"]) + fee == AMOUNT
    assert refund_event.payload["refund_type"] == "RF-03"


# ---- RTO and refunds ----

@pytest.mark.parametrize("scenario,reason", [
    ("rto_01_refused", "refused_by_customer"),
    ("rto_03_address", "address_not_found"),
    ("rto_05_carrier", "carrier_damage"),
])
def test_single_failed_attempt_then_return(scenario, reason):
    spec = make(scenario)
    failed = [e for e in spec.events if e.event_type == E.DELIVERY_FAILED]
    assert failed[0].payload["reason"] == reason
    assert has(spec, E.RETURNED_TO_STORE)
    assert not carrier_delivered(spec)
    refund_event = first(spec, E.REFUND_COMPLETED)
    assert refund_event.payload["refund_type"] == "RF-06"
    assert Decimal(refund_event.payload["amount_sar"]) == Decimal("950.00")


def test_rto_02_fails_first_attempt_before_second_attempt():
    spec = make("rto_02_unavailable")
    attempts = [e for e in spec.events if e.event_type == E.DELIVERY_ATTEMPTED]
    fails = [e for e in spec.events if e.event_type == E.DELIVERY_FAILED]
    assert len(attempts) == 2
    assert fails[0].occurred_at_utc < attempts[1].occurred_at_utc
    assert first(spec, E.RETURNED_TO_STORE).occurred_at_utc > fails[-1].occurred_at_utc


def test_rto_06_store_claims_delivery_before_carrier_failure():
    spec = make("rto_06_store_claim")
    claim = first(spec, E.DELIVERED)
    failure = first(spec, E.DELIVERY_FAILED)
    assert claim.actor == ActorType.STORE
    assert claim.occurred_at_utc < failure.occurred_at_utc
    assert not carrier_delivered(spec)


def test_lost_parcel_has_no_out_for_delivery_and_is_returned():
    spec = make("rto_07_lost")
    assert has(spec, E.IN_TRANSIT)
    assert not has(spec, E.OUT_FOR_DELIVERY)
    assert has(spec, E.RETURNED_TO_STORE)


def test_past_due_refund_comes_after_deadline_with_no_delivery():
    spec = make("past_due_refund")
    deadline = spec.promised_delivery_at_utc + timedelta(hours=cfg.GRACE_PERIOD_HOURS)
    assert first(spec, E.REFUND_REQUESTED).occurred_at_utc > deadline
    assert not has(spec, E.DELIVERED)
    assert first(spec, E.REFUND_COMPLETED).payload["amount_sar"] == str(AMOUNT)


@pytest.mark.parametrize("scenario", [
    "rf_01_mismatch", "rf_05_damaged", "rf_07_goodwill", "rf_08_post_delivery",
])
def test_post_delivery_requests_come_after_delivery(scenario):
    for seed in range(20):
        spec = make(scenario, seed)
        delivered = first(spec, E.DELIVERED)
        request = first(spec, E.REFUND_REQUESTED)
        assert request.occurred_at_utc > delivered.occurred_at_utc


def test_goodwill_refund_is_partial():
    spec = make("rf_07_goodwill")
    assert Decimal(first(spec, E.REFUND_COMPLETED).payload["amount_sar"]) == Decimal("100.00")


def test_rf08_is_mostly_rejected():
    rejected = 0
    for seed in range(200):
        spec = make("rf_08_post_delivery", seed)
        if not has(spec, E.REFUND_INITIATED):
            rejected += 1
            assert first(spec, E.REFUND_REQUESTED).payload["decision"] == "rejected"
    assert rejected > 150


# ---- Fraud scenarios (Step 4c) ----

def test_fraud_ring_keeps_goods_with_full_refund():
    for seed in range(50):
        spec = make("fraud_ring_phone", seed)
        assert carrier_delivered(spec)
        refund = first(spec, E.REFUND_COMPLETED)
        assert refund.payload["refund_type"] == "RF-08"
        assert Decimal(refund.payload["amount_sar"]) == AMOUNT


def test_fraud_cancel_burst_uses_before_dispatch_fee():
    for seed in range(50):
        spec = make("fraud_cancel_burst", seed)
        assert has(spec, E.CANCELLED_BEFORE_DISPATCH)
        assert not has(spec, E.DISPATCHED)


def test_fraud_high_value_gets_full_rf01_refund():
    spec = make("fraud_high_value_new")
    assert carrier_delivered(spec)
    refund = first(spec, E.REFUND_COMPLETED)
    assert refund.payload["refund_type"] == "RF-01"
    assert Decimal(refund.payload["amount_sar"]) == AMOUNT


def test_fraud_store_collusion_store_claims_then_customer_refunded():
    for seed in range(50):
        spec = make("fraud_store_collusion", seed)
        claim = first(spec, E.DELIVERED)
        failure = first(spec, E.DELIVERY_FAILED)
        assert claim.actor == ActorType.STORE
        assert claim.occurred_at_utc < failure.occurred_at_utc
        assert first(spec, E.REFUND_COMPLETED).payload["refund_type"] == "RF-06"



def test_happy_path_carrier_gaps_stay_under_stuck_threshold():
    worst = 0.0
    for seed in range(100):
        spec = make("happy_path", seed)
        moves = [e for e in spec.events
                 if e.event_type in CARRIER_MOVES and e.actor == ActorType.CARRIER]
        for a, b in zip(moves, moves[1:]):
            gap = business_minutes_between(a.occurred_at_utc, b.occurred_at_utc, CARRIER_SCHEDULE)
            worst = max(worst, gap)
    assert worst <= DELIVERY_STUCK_MIN

# ---- Packing delay (Step 5d) ----

def test_packing_delay_pushes_packing_start_past_threshold():
    minutes = []
    for seed in range(200):
        spec = make("store_packing_delay", seed)
        pack_start = first(spec, E.PACKING_STARTED).occurred_at_utc
        accepted = first(spec, E.STORE_ACCEPTED).occurred_at_utc
        minutes.append(business_minutes_between(accepted, pack_start, STORE_SCHEDULE))
    assert np.median(minutes) > 180


def test_happy_path_rarely_has_slow_packing_start():
    slow = 0
    for seed in range(200):
        spec = make("happy_path", seed)
        pack_start = first(spec, E.PACKING_STARTED).occurred_at_utc
        accepted = first(spec, E.STORE_ACCEPTED).occurred_at_utc
        if business_minutes_between(accepted, pack_start, STORE_SCHEDULE) > 180:
            slow += 1
    assert slow <= 5


# ---- Business-hours and dispatch-delay checks (Step 6b) ----

def _inside_hours(at, schedule):
    local = to_riyadh(at)
    window = open_window(local.date(), schedule)
    return window is not None and window[0] <= local <= window[1]


@pytest.mark.parametrize("scenario", sorted(cfg.SCENARIO_WEIGHTS))
def test_store_and_carrier_events_fall_inside_their_hours(scenario):
    for seed in range(30):
        spec = make(scenario, seed)
        for e in spec.events:
            if e.actor == ActorType.STORE:
                assert _inside_hours(e.occurred_at_utc, STORE_SCHEDULE), \
                    f"{scenario} seed {seed}: store {e.event_type.value} outside hours"
            if e.actor == ActorType.CARRIER:
                assert _inside_hours(e.occurred_at_utc, CARRIER_SCHEDULE), \
                    f"{scenario} seed {seed}: carrier {e.event_type.value} outside hours"


def test_store_dispatch_delay_dispatches_on_a_later_day():
    for seed in range(50):
        spec = make("store_dispatch_delay", seed)
        packed = to_riyadh(first(spec, E.PACKED).occurred_at_utc).date()
        dispatched_local = to_riyadh(first(spec, E.DISPATCHED).occurred_at_utc)
        assert dispatched_local.date() > packed
        assert dispatched_local.weekday() in STORE_SCHEDULE.dispatch_weekdays


def test_dispatch_lands_on_a_dispatch_day_through_ramadan():
    from app.lifecycle.business_calendar import RIYADH, holiday_name

    origin = datetime(2026, 2, 18, 0, 0, tzinfo=RIYADH).astimezone(UTC)
    bad = []
    for step in range(30 * 48):              # 30 days in 30-minute steps
        created = origin + timedelta(minutes=30 * step)
        for seed in range(3):
            spec = build_physical_deal(
                np.random.default_rng(seed), customer_id=1, store_id=1,
                store_city="Riyadh", customer_city="Jeddah",
                created_at_utc=created, amount_sar=AMOUNT, scenario="happy_path",
            )
            dispatched = to_riyadh(first(spec, E.DISPATCHED).occurred_at_utc)
            if (dispatched.weekday() not in STORE_SCHEDULE.dispatch_weekdays
                    or holiday_name(dispatched.date()) is not None):
                bad.append((created.isoformat(), dispatched.isoformat()))
    assert not bad, bad[:3]