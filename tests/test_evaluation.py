from datetime import datetime, timezone
from decimal import Decimal

import numpy as np

from app.lifecycle.detector import view_from_spec
from app.lifecycle.evaluation import OUTCOMES
from app.lifecycle.generator import build_physical_deal
from app.lifecycle.models import WarningType as W

UTC = timezone.utc
CREATED = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)


def make(scenario, seed=1):
    return build_physical_deal(
        np.random.default_rng(seed),
        customer_id=1,
        store_id=1,
        store_city="Riyadh",
        customer_city="Jeddah",
        created_at_utc=CREATED,
        amount_sar=Decimal("1000.00"),
        scenario=scenario,
    )


def stuck_outcome(scenario, seed=1):
    return OUTCOMES[W.DELIVERY_STUCK](view_from_spec(make(scenario, seed)))


def test_past_due_parcel_is_a_stuck_problem():
    out = stuck_outcome("past_due_refund")
    assert out.problem
    assert out.problem_at is not None


def test_lost_parcel_is_a_stuck_problem():
    assert stuck_outcome("rto_07_lost").problem


def test_refusal_is_not_a_stuck_problem():
    # The parcel reached the attempt stage, so this is an RTO, not a silent parcel.
    for seed in range(20):
        assert not stuck_outcome("rto_01_refused", seed).problem


def test_unavailable_recipient_is_not_a_stuck_problem():
    for seed in range(20):
        assert not stuck_outcome("rto_02_unavailable", seed).problem


def test_cancelled_deal_is_not_a_stuck_problem():
    assert not stuck_outcome("cancel_after_dispatch").problem


def test_delivered_deal_is_not_a_stuck_problem():
    assert not stuck_outcome("happy_path").problem

# ---- Lateness attribution (Step 5e) ----

def _late_causes(scenario, seed):
    v = view_from_spec(make(scenario, seed))
    return (
        OUTCOMES[W.STORE_NOT_ACCEPTING](v).problem,   # store-caused
        OUTCOMES[W.DELIVERY_DELAY](v).problem,        # carrier-caused
    )


def test_store_delay_lateness_is_store_caused():
    for seed in range(20):
        store_caused, carrier_caused = _late_causes("store_delay", seed)
        assert store_caused
        assert not carrier_caused


def test_delivery_delay_lateness_is_carrier_caused():
    for seed in range(20):
        store_caused, carrier_caused = _late_causes("delivery_delay", seed)
        assert carrier_caused
        assert not store_caused


def test_happy_path_lateness_is_rarely_store_caused():
    store_caused_count = sum(_late_causes("happy_path", s)[0] for s in range(50))
    assert store_caused_count <= 2


def test_lateness_causes_are_disjoint():
    for scenario in ("store_delay", "delivery_delay", "happy_path", "store_packing_delay"):
        for seed in range(30):
            store_caused, carrier_caused = _late_causes(scenario, seed)
            assert not (store_caused and carrier_caused)