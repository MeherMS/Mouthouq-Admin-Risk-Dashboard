from datetime import datetime, timedelta, timezone
from decimal import Decimal

import numpy as np
import pytest

from app.lifecycle.detector import view_from_spec
from app.lifecycle.events import EventType as E
from app.lifecycle.generator import build_physical_deal
from app.lifecycle.store_stats import check_consistency, compute_store_stats

UTC = timezone.utc
CREATED = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)
AMOUNT = Decimal("1000.00")


def deals(scenario, n, store_id=1, created=CREATED):
    out = []
    for seed in range(n):
        spec = build_physical_deal(
            np.random.default_rng(seed),
            customer_id=1,
            store_id=store_id,
            store_city="Riyadh",
            customer_city="Jeddah",
            created_at_utc=created,
            amount_sar=AMOUNT,
            scenario=scenario,
        )
        out.append((view_from_spec(spec, store_id=store_id), spec))
    return out


def views(pairs):
    return [v for v, _ in pairs]


def test_store_delay_store_has_full_delay_rate():
    rows = compute_store_stats(views(deals("store_delay", 30)), as_of=CREATED + timedelta(days=1))
    assert len(rows) == 1
    assert rows[0].delay_rate == 1.0


def test_store_delay_has_slower_acceptance_than_happy_path():
    as_of = CREATED + timedelta(days=1)
    slow = compute_store_stats(views(deals("store_delay", 30)), as_of)[0]
    fast = compute_store_stats(views(deals("happy_path", 30, store_id=2)), as_of)[0]
    assert slow.acceptance_minutes_median > fast.acceptance_minutes_median


def test_store_claims_are_counted_for_rto_06():
    rows = compute_store_stats(views(deals("rto_06_store_claim", 25)), CREATED + timedelta(days=1))
    assert rows[0].mismatch_count == 25
    assert rows[0].rto_rate == 1.0


def test_happy_path_store_has_no_claims_or_returns():
    row = compute_store_stats(views(deals("happy_path", 30, store_id=3)), CREATED + timedelta(days=1))[0]
    assert row.mismatch_count == 0
    assert row.rto_rate == 0.0


def test_deals_outside_window_are_excluded():
    as_of = CREATED + timedelta(days=200)
    assert compute_store_stats(views(deals("happy_path", 10)), as_of) == []


def test_store_with_no_deals_in_window_has_no_row():
    rows = compute_store_stats(views(deals("happy_path", 5)), CREATED + timedelta(days=1))
    assert [r.store_id for r in rows] == [1]


@pytest.mark.parametrize("scenario", [
    "happy_path", "store_delay", "delivery_delay", "rto_02_unavailable",
    "cancel_after_dispatch", "rf_08_post_delivery", "fraud_store_collusion",
])
def test_generated_deals_pass_consistency_check(scenario):
    for view, spec in deals(scenario, 20):
        assert check_consistency(view, spec.closed_at_utc) == []


def test_consistency_check_catches_closed_at_mismatch():
    view, spec = deals("happy_path", 1)[0]
    wrong_close = spec.closed_at_utc + timedelta(hours=1)
    assert "closed_at_utc differs from last event" in check_consistency(view, wrong_close)


def test_consistency_check_catches_missing_close():
    view, _ = deals("happy_path", 1)[0]
    assert "closed_at_utc is null" in check_consistency(view, None)