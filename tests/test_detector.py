from datetime import datetime, timedelta, timezone
from decimal import Decimal

import numpy as np
import pytest

from app.lifecycle.detector import Context, Ev, detect, view_from_spec
from app.lifecycle.events import EventType as E
from app.lifecycle.evaluation import OUTCOMES
from app.lifecycle.generator import build_physical_deal
from app.lifecycle.models import ActorType, WarningType as W

UTC = timezone.utc
# Tuesday 1 Dec 2026, 11:00 Riyadh.
CREATED = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)
AMOUNT = Decimal("1000.00")
NO_CTX = Context(phone_peers=0, customer_events=())


def make(scenario, seed=1):
    return build_physical_deal(
        np.random.default_rng(seed),
        customer_id=1,
        store_id=1,
        store_city="Riyadh",
        customer_city="Jeddah",
        created_at_utc=CREATED,
        amount_sar=AMOUNT,
        scenario=scenario,
    )


def fires(spec, wtype, ctx=NO_CTX):
    return [w for w in detect(view_from_spec(spec), ctx) if w.warning_type == wtype]


def first(spec, etype):
    return next(e for e in spec.events if e.event_type == etype)


# ---- Basic contract ----

@pytest.mark.parametrize("scenario", [
    "happy_path", "store_delay", "delivery_delay", "rto_02_unavailable", "rf_07_goodwill",
])
def test_at_most_one_warning_per_type(scenario):
    for seed in range(20):
        found = detect(view_from_spec(make(scenario, seed)), NO_CTX)
        types = [w.warning_type for w in found]
        assert len(types) == len(set(types))


# ---- Store side ----

def test_store_delay_fires_store_not_accepting():
    for seed in range(50):
        assert fires(make("store_delay", seed), W.STORE_NOT_ACCEPTING)


def test_happy_path_rarely_fires_store_not_accepting():
    count = sum(bool(fires(make("happy_path", s), W.STORE_NOT_ACCEPTING)) for s in range(200))
    assert count <= 5


def test_store_not_accepting_fires_before_acceptance():
    for seed in range(20):
        spec = make("store_delay", seed)
        w = fires(spec, W.STORE_NOT_ACCEPTING)[0]
        assert w.fire_at < first(spec, E.STORE_ACCEPTED).occurred_at_utc


# ---- Delivery side ----

def test_delivery_delay_fires_before_promise():
    for seed in range(50):
        spec = make("delivery_delay", seed)
        w = fires(spec, W.DELIVERY_DELAY)
        assert w
        assert w[0].fire_at < spec.promised_delivery_at_utc


def test_lost_parcel_triggers_delivery_stuck():
    for seed in range(20):
        assert fires(make("rto_07_lost", seed), W.DELIVERY_STUCK)


def test_second_failed_attempt_triggers_rto_risk():
    for seed in range(20):
        assert fires(make("rto_02_unavailable", seed), W.RTO_RISK)


def test_refusal_triggers_rto_risk_on_first_attempt():
    for seed in range(20):
        spec = make("rto_01_refused", seed)
        w = fires(spec, W.RTO_RISK)
        assert w
        assert w[0].fire_at == first(spec, E.DELIVERY_FAILED).occurred_at_utc


def test_carrier_damage_does_not_trigger_rto_risk_on_first_attempt():
    for seed in range(20):
        assert not fires(make("rto_05_carrier", seed), W.RTO_RISK)

# ---- Customer history and shared phone ----

def test_refund_anomaly_needs_a_refund_request_in_the_last_90_days():
    spec = make("rf_07_goodwill")
    req = first(spec, E.REFUND_REQUESTED).occurred_at_utc
    recent = Ev(E.REFUND_REQUESTED, ActorType.CUSTOMER, req - timedelta(days=10), {})
    old = Ev(E.REFUND_REQUESTED, ActorType.CUSTOMER, req - timedelta(days=120), {})
    assert fires(spec, W.REFUND_ANOMALY, Context(0, (recent,)))
    assert not fires(spec, W.REFUND_ANOMALY, Context(0, (old,)))


def test_fraud_signal_follows_shared_phone_count():
    spec = make("happy_path")
    assert fires(spec, W.FRAUD_SIGNAL, Context(phone_peers=1, customer_events=()))
    assert not fires(spec, W.FRAUD_SIGNAL, Context(phone_peers=0, customer_events=()))


# ---- Outcomes ----

def test_store_delay_counts_as_a_promise_miss():
    out = OUTCOMES[W.STORE_NOT_ACCEPTING](view_from_spec(make("store_delay")))
    assert out.problem


def test_packing_delay_fires_before_packing_starts():
    for seed in range(50):
        spec = make("store_packing_delay", seed)
        w = fires(spec, W.PACKING_DELAY)
        assert w
        assert w[0].fire_at < first(spec, E.PACKING_STARTED).occurred_at_utc

# ---- Dispatch delay (Step 6b) ----

def test_dispatch_delay_fires_for_store_dispatch_delay():
    fired = sum(bool(fires(make("store_dispatch_delay", s), W.DISPATCH_DELAY))
                for s in range(100))
    assert fired >= 10


def test_dispatch_delay_fires_before_dispatch():
    for seed in range(100):
        spec = make("store_dispatch_delay", seed)
        w = fires(spec, W.DISPATCH_DELAY)
        if w:
            assert w[0].fire_at < first(spec, E.DISPATCHED).occurred_at_utc


def test_happy_path_rarely_fires_dispatch_delay():
    fired = sum(bool(fires(make("happy_path", s), W.DISPATCH_DELAY)) for s in range(200))
    assert fired <= 5