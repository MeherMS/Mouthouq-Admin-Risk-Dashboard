"""
Checkpoint dataset for the late-delivery model (Phase 4, simple approach).

One row per (deal, checkpoint). A checkpoint is an event that marks progress:
order_created, store_accepted, packed, handed_to_carrier.

Features use only information known at the checkpoint time t:
  - events strictly before t
  - outcomes of other deals whose promise fell before t

Target late = 1 when the carrier did not deliver by the promised time.
This matches evaluation.py: no grace period, store "delivered" claims ignored,
cancelled deals excluded.
Only deals whose promise is before the data horizon are labelled.
Cancelled deals get no rows, but they count in customer history.

The pure functions take plain dicts, so they can be tested without a database.
load_inputs() is the only function that touches the database.
"""
from bisect import bisect_left
from collections import defaultdict
from datetime import timedelta, timezone

import numpy as np
import pandas as pd
from sqlalchemy import func

from app.lifecycle.events import EventType
from app.lifecycle.models import ActorType, EventLog, LifecycleDeal

WINDOW = timedelta(days=90)
MIN_STORE_HISTORY = 10   # labelled outcomes needed in the store window
MIN_ACCEPT_HISTORY = 5   # store acceptance times needed in the window

CHECKPOINTS = {
    EventType.ORDER_CREATED: 0,
    EventType.STORE_ACCEPTED: 1,
    EventType.PACKED: 2,
    EventType.HANDED_TO_CARRIER: 3,
}
STAGE_NAMES = {0: "order_created", 1: "store_accepted", 2: "packed", 3: "handed_to_carrier"}
CANCEL_EVENTS = {EventType.CANCELLED_BEFORE_DISPATCH, EventType.CANCELLED_AFTER_DISPATCH}
NEEDED_EVENTS = list(set(CHECKPOINTS) | CANCEL_EVENTS | {EventType.DELIVERED})

FEATURES = [
    "stage",
    "minutes_to_promise",
    "store_late_rate_90d",
    "store_accept_median_min_90d",
    "customer_deals_prior_90d",
    "customer_cancels_90d",
]

COLUMNS = [
    "deal_id",
    "customer_id",
    "store_id",
    "deal_created_at",
    "checkpoint_at",
    "stage",
    "stage_name",
    "minutes_to_promise",
    "minutes_since_order",
    "store_late_rate_90d",
    "store_accept_median_min_90d",
    "customer_deals_prior_90d",
    "customer_cancels_90d",
    "late",
    "scenario",
]


def _utc(dt):
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _first(evs, types):
    """Time of the first event whose type is in `types`, or None."""
    return next((ts for et, ts in evs if et in types), None)


def load_inputs(session):
    """Reads deals, the events this step needs, and the data horizon."""
    deals = {}
    for d in session.query(LifecycleDeal).all():
        deals[d.id] = {
            "customer_id": d.customer_id,
            "store_id": d.store_id,
            "created": _utc(d.created_at_utc),
            "promised": _utc(d.promised_delivery_at_utc) if d.promised_delivery_at_utc else None,
            "scenario": d.synthetic_scenario,  # reporting only, never a feature
        }

    # Horizon uses all events, not only the needed types.
    horizon = _utc(session.query(func.max(EventLog.occurred_at_utc)).scalar())

    events = defaultdict(list)
    rows = (
        session.query(
            EventLog.deal_id, EventLog.event_type, EventLog.actor, EventLog.occurred_at_utc
        )
        .filter(EventLog.event_type.in_(NEEDED_EVENTS))
        .order_by(EventLog.occurred_at_utc)
    )
    for deal_id, etype, actor, ts in rows:
        # Only the carrier's delivery counts, as in evaluation.py.
        # Store "delivered" claims are not deliveries.
        if etype == EventType.DELIVERED and actor != ActorType.CARRIER:
            continue
        events[deal_id].append((etype, _utc(ts)))

    return deals, dict(events), horizon


def label_deals(deals, events, horizon):
    """
    Labels deals whose promise is before the horizon.
    Cancelled deals and deals with no promise are not labelled.
    late = 1 when the carrier did not deliver by the promised time.
    """
    labelled = {}
    for did, d in deals.items():
        evs = events.get(did, [])
        if d["promised"] is None or _first(evs, CANCEL_EVENTS) is not None:
            continue
        deadline = d["promised"]
        if deadline > horizon:
            continue
        delivered = _first(evs, {EventType.DELIVERED})
        labelled[did] = {
            "deadline": deadline,
            "late": int(delivered is None or delivered > deadline),
        }
    return labelled


def build_checkpoints(deals, events, horizon,
                      min_store_history=MIN_STORE_HISTORY,
                      min_accept_history=MIN_ACCEPT_HISTORY):
    """
    Returns (DataFrame with one row per kept checkpoint, stats dict).
    Rows with too little store history are dropped and counted in stats.
    """
    labelled = label_deals(deals, events, horizon)

    # Customer history uses all deals, including cancelled ones.
    cust_created = defaultdict(list)
    cust_cancels = defaultdict(list)
    for did, d in deals.items():
        cust_created[d["customer_id"]].append(d["created"])
        cancel_at = _first(events.get(did, []), CANCEL_EVENTS)
        if cancel_at is not None:
            cust_cancels[d["customer_id"]].append(cancel_at)
    for lst in list(cust_created.values()) + list(cust_cancels.values()):
        lst.sort()

    # Store acceptance times, minutes from order to acceptance. All deals count.
    accepts = defaultdict(list)
    for did, d in deals.items():
        a = _first(events.get(did, []), {EventType.STORE_ACCEPTED})
        if a is not None:
            accepts[d["store_id"]].append((a, (a - d["created"]).total_seconds() / 60))
    accept_index = {}
    for sid, rows in accepts.items():
        rows.sort()
        accept_index[sid] = ([t for t, _ in rows], np.array([m for _, m in rows]))

    # Store outcomes, keyed by deadline (the time each outcome becomes known).
    outcomes = defaultdict(list)
    for did, L in labelled.items():
        outcomes[deals[did]["store_id"]].append((L["deadline"], L["late"]))
    outcome_index = {}
    for sid, rows in outcomes.items():
        rows.sort()
        keys = [k for k, _ in rows]
        prefix = np.concatenate([[0], np.cumsum([late for _, late in rows])])
        outcome_index[sid] = (keys, prefix)

    stats = {
        "labelled_deals": len(labelled),
        "checkpoints_seen": 0,
        "dropped_after_promise": 0,
        "dropped_thin_store_history": 0,
        "dropped_thin_accept_history": 0,
    }
    out = []
    for did, L in labelled.items():
        d = deals[did]
        for et, t in events.get(did, []):
            stage = CHECKPOINTS.get(et)
            if stage is None:
                continue
            stats["checkpoints_seen"] += 1
            if t >= d["promised"]:
                stats["dropped_after_promise"] += 1
                continue

            # Store late rate: outcomes known in [t - 90d, t).
            keys, prefix = outcome_index.get(d["store_id"], ([], np.array([0])))
            lo = bisect_left(keys, t - WINDOW)
            hi = bisect_left(keys, t)
            n = hi - lo
            if n < min_store_history:
                stats["dropped_thin_store_history"] += 1
                continue
            late_rate = (prefix[hi] - prefix[lo]) / n

            # Store acceptance median: acceptances in [t - 90d, t).
            atimes, aminutes = accept_index.get(d["store_id"], ([], np.array([])))
            alo = bisect_left(atimes, t - WINDOW)
            ahi = bisect_left(atimes, t)
            if ahi - alo < min_accept_history:
                stats["dropped_thin_accept_history"] += 1
                continue
            accept_median = float(np.median(aminutes[alo:ahi]))

            # Customer prior deals: created in [t - 90d, this deal's creation).
            c_created = cust_created[d["customer_id"]]
            prior_deals = bisect_left(c_created, d["created"]) - bisect_left(c_created, t - WINDOW)

            # Customer cancellations: cancelled in [t - 90d, t).
            c_cancels = cust_cancels.get(d["customer_id"], [])
            cancels_90d = bisect_left(c_cancels, t) - bisect_left(c_cancels, t - WINDOW)

            out.append({
                "deal_id": did,
                "customer_id": d["customer_id"],
                "store_id": d["store_id"],
                "deal_created_at": d["created"],
                "checkpoint_at": t,
                "stage": stage,
                "stage_name": STAGE_NAMES[stage],
                "minutes_to_promise": (d["promised"] - t).total_seconds() / 60,
                "minutes_since_order": (t - d["created"]).total_seconds() / 60,
                "store_late_rate_90d": float(late_rate),
                "store_accept_median_min_90d": accept_median,
                "customer_deals_prior_90d": max(0, prior_deals),
                "customer_cancels_90d": cancels_90d,
                "late": L["late"],
                "scenario": d["scenario"],  # reporting only
            })

    stats["rows_kept"] = len(out)
    return pd.DataFrame(out, columns=COLUMNS), stats