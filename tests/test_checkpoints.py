from datetime import datetime, timedelta, timezone

from app.lifecycle.checkpoints import build_checkpoints, label_deals
from app.lifecycle.events import EventType as E

T0 = datetime(2026, 3, 1, tzinfo=timezone.utc)
H = timedelta(hours=1)


def deal(customer, store=1, created=T0, promise_h=48):
    return {
        "customer_id": customer,
        "store_id": store,
        "created": created,
        "promised": created + timedelta(hours=promise_h),
        "scenario": "test",
    }


def test_labels_use_promise_not_grace():
    deals = {
        1: deal(1),                                   # promise T0+48h, delivered 40h: on time
        2: deal(2),                                   # delivered 60h: after promise, late
        3: deal(3),                                   # never delivered: late
        4: deal(4, created=T0 + timedelta(days=4)),   # promise after horizon: not labelled
    }
    events = {
        1: [(E.ORDER_CREATED, T0), (E.DELIVERED, T0 + 40 * H)],
        2: [(E.ORDER_CREATED, T0), (E.DELIVERED, T0 + 60 * H)],
        3: [(E.ORDER_CREATED, T0)],
        4: [(E.ORDER_CREATED, T0 + timedelta(days=4))],
    }
    labels = label_deals(deals, events, horizon=T0 + timedelta(days=5))
    assert labels[1]["late"] == 0
    assert labels[2]["late"] == 1
    assert labels[3]["late"] == 1
    assert 4 not in labels


def test_cancelled_deals_are_not_labelled():
    deals = {1: deal(1)}
    events = {1: [(E.ORDER_CREATED, T0), (E.CANCELLED_BEFORE_DISPATCH, T0 + H)]}
    assert label_deals(deals, events, horizon=T0 + timedelta(days=5)) == {}


def _store_rows_for_deal_2(created_b):
    deals = {
        1: deal(1, store=1),                       # promise T0+48h, on time
        2: deal(2, store=1, created=created_b),
    }
    events = {
        1: [(E.ORDER_CREATED, T0), (E.STORE_ACCEPTED, T0 + H), (E.DELIVERED, T0 + 40 * H)],
        2: [(E.ORDER_CREATED, created_b)],
    }
    df, _ = build_checkpoints(
        deals, events, horizon=T0 + timedelta(days=10),
        min_store_history=1, min_accept_history=1,
    )
    return df[df.deal_id == 2]


def test_outcome_not_used_before_its_deadline():
    # Deal 1's outcome is known at its promise, T0+48h.
    # Deal 2 orders at T0+10h: no outcome is known yet.
    assert _store_rows_for_deal_2(T0 + 10 * H).empty
    # Deal 2 orders at T0+80h: deal 1's outcome is now known.
    rows = _store_rows_for_deal_2(T0 + 80 * H)
    assert len(rows) == 1
    assert rows.iloc[0]["store_late_rate_90d"] == 0.0


def test_cancelled_deals_have_no_rows_but_count_in_customer_history():
    deals = {
        1: deal(5, store=1, created=T0),                       # customer 5, cancelled
        2: deal(6, store=1, created=T0 - timedelta(days=5)),   # store history
        3: deal(5, store=1, created=T0 + 2 * H),               # row checked below
    }
    events = {
        1: [(E.ORDER_CREATED, T0), (E.CANCELLED_BEFORE_DISPATCH, T0 + H)],
        2: [
            (E.ORDER_CREATED, T0 - timedelta(days=5)),
            (E.STORE_ACCEPTED, T0 - timedelta(days=5) + H),
            (E.DELIVERED, T0 - timedelta(days=5) + 40 * H),
        ],
        3: [(E.ORDER_CREATED, T0 + 2 * H)],
    }
    df, _ = build_checkpoints(
        deals, events, horizon=T0 + timedelta(days=10),
        min_store_history=1, min_accept_history=1,
    )
    assert 1 not in set(df.deal_id)
    row = df[df.deal_id == 3].iloc[0]
    assert row["customer_cancels_90d"] == 1
    assert row["customer_deals_prior_90d"] == 1