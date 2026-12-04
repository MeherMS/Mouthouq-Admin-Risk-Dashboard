"""
Rules detector v1 (roadmap v2, section 6).

Input is what a live system would have at each moment: the deal's events,
the customer's phone and signup time, and the customer's earlier events.
It never sees synthetic_scenario, synthetic_profile, is_fraud, or default_label.

Each rule returns at most one warning per deal, timed at the moment the rule
could first act. No rule reads an event that happened after its fire time.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.lifecycle.business_calendar import (
    CARRIER_SCHEDULE,
    RIYADH,
    STORE_SCHEDULE,
    add_business_minutes,
    to_riyadh,
)
from app.lifecycle.events import EventType as E
from app.lifecycle.models import ActorType, WarningType as W

# Thresholds from roadmap section 6 where the roadmap gives one.
STORE_NOT_ACCEPTING_MIN = 120   # store business minutes after order
PACKING_DELAY_MIN = 180         # store business minutes after acceptance
DISPATCH_LEAD_HOURS = 2         # hours before the dispatch cutoff
DELIVERY_STUCK_MIN = 720        # carrier business minutes without movement (12 hours)
REFUND_WINDOW_DAYS = 90
CANCEL_WINDOW_DAYS = 30

CARRIER_MOVES = frozenset({
    E.HANDED_TO_CARRIER, E.IN_TRANSIT, E.OUT_FOR_DELIVERY,
    E.DELIVERY_ATTEMPTED, E.DELIVERY_FAILED, E.RETURNED_TO_STORE, E.DELIVERED,
})
TERMINAL_MOVES = frozenset({E.DELIVERED, E.RETURNED_TO_STORE})


@dataclass(frozen=True)
class Ev:
    type: E
    actor: ActorType
    at: datetime            # aware UTC
    payload: dict


@dataclass(frozen=True)
class DealView:
    deal_id: int
    customer_id: int
    store_id: int
    created_at: datetime
    promised_at: datetime
    amount: object          # Decimal
    events: tuple           # of Ev, sorted by at


@dataclass(frozen=True)
class Context:
    phone_peers: int        # other accounts with the same phone that signed up before the order
    customer_events: tuple  # Ev from this customer's other deals


@dataclass(frozen=True)
class DetectedWarning:
    warning_type: W
    fire_at: datetime
    reason: str


def view_from_spec(spec, deal_id: int = 0, customer_id: int = 1, store_id: int = 1) -> DealView:
    """Build a DealView from a generated DealSpec (used in tests)."""
    events = tuple(sorted(
        (Ev(e.event_type, e.actor, e.occurred_at_utc, e.payload or {}) for e in spec.events),
        key=lambda ev: ev.at,
    ))
    return DealView(
        deal_id=deal_id,
        customer_id=customer_id,
        store_id=store_id,
        created_at=spec.created_at_utc,
        promised_at=spec.promised_delivery_at_utc,
        amount=spec.amount_sar,
        events=events,
    )


# ---------- Helpers ----------

def _events(d: DealView, etype, actor=None) -> list[Ev]:
    return [e for e in d.events if e.type == etype and (actor is None or e.actor == actor)]


def _first(d: DealView, etype, actor=None) -> Ev | None:
    matches = _events(d, etype, actor)
    return matches[0] if matches else None


def _cancelled_by(d: DealView, t: datetime) -> bool:
    return any(e.type == E.CANCELLATION_REQUESTED and e.at <= t for e in d.events)


# ---------- Rules ----------

def _store_not_accepting(d: DealView, c: Context) -> DetectedWarning | None:
    t = add_business_minutes(d.created_at, STORE_NOT_ACCEPTING_MIN, STORE_SCHEDULE)
    if _cancelled_by(d, t):
        return None
    if any(e.type == E.STORE_ACCEPTED and e.at <= t for e in d.events):
        return None
    return DetectedWarning(W.STORE_NOT_ACCEPTING, t, "no store acceptance within 2 store hours")


def _packing_delay(d: DealView, c: Context) -> DetectedWarning | None:
    acc = _first(d, E.STORE_ACCEPTED)
    if acc is None:
        return None
    t = add_business_minutes(acc.at, PACKING_DELAY_MIN, STORE_SCHEDULE)
    if _cancelled_by(d, t):
        return None
    if any(e.type == E.PACKING_STARTED and e.at <= t for e in d.events):
        return None
    return DetectedWarning(W.PACKING_DELAY, t, "packing not started 3 store hours after acceptance")


def _dispatch_delay(d: DealView, c: Context) -> DetectedWarning | None:
    packed = _first(d, E.PACKED)
    if packed is None:
        return None
    local = to_riyadh(packed.at)
    if local.weekday() not in STORE_SCHEDULE.dispatch_weekdays:
        return None
    cutoff = datetime.combine(local.date(), STORE_SCHEDULE.dispatch_cutoff, tzinfo=RIYADH)
    t = (cutoff - timedelta(hours=DISPATCH_LEAD_HOURS)).astimezone(timezone.utc)
    if packed.at >= t:
        return None
    if _cancelled_by(d, t):
        return None
    if any(e.type == E.DISPATCHED and e.at <= t for e in d.events):
        return None
    return DetectedWarning(W.DISPATCH_DELAY, t, "packed but not dispatched 2 hours before cutoff")


def _delivery_delay(d: DealView, c: Context) -> DetectedWarning | None:
    # Fires at the first carrier ETA that is later than the promise.
    for e in d.events:
        if e.type != E.IN_TRANSIT:
            continue
        eta_raw = (e.payload or {}).get("eta_utc")
        if not eta_raw:
            continue
        eta = datetime.fromisoformat(eta_raw)
        if eta > d.promised_at:
            return DetectedWarning(W.DELIVERY_DELAY, e.at, f"carrier ETA {eta.isoformat()} is after the promise")
    return None


def _delivery_stuck(d: DealView, c: Context) -> DetectedWarning | None:
    moves = [e for e in d.events if e.type in CARRIER_MOVES and e.actor == ActorType.CARRIER]
    for i, prev in enumerate(moves):
        if prev.type in TERMINAL_MOVES:
            return None
        nxt = moves[i + 1].at if i + 1 < len(moves) else None
        limit = add_business_minutes(prev.at, DELIVERY_STUCK_MIN, CARRIER_SCHEDULE)
        if nxt is None or nxt > limit:
            return DetectedWarning(W.DELIVERY_STUCK, limit, "no carrier movement for 12 business hours")
    return None

# Reasons that are detectable at the first failed attempt (roadmap section 5.2:
# RTO-01 "Yes, at refusal", RTO-03 "Yes, at first attempt").
EARLY_FAIL_REASONS = frozenset({"refused_by_customer", "address_not_found"})


def _rto_risk(d: DealView, c: Context) -> DetectedWarning | None:
    fails = _events(d, E.DELIVERY_FAILED, ActorType.CARRIER)
    if not fails:
        return None
    first_fail = fails[0]
    reason = (first_fail.payload or {}).get("reason")
    if reason in EARLY_FAIL_REASONS:
        return DetectedWarning(W.RTO_RISK, first_fail.at, f"first failed attempt: {reason}")
    if len(fails) >= 2:
        return DetectedWarning(W.RTO_RISK, fails[1].at, "second failed delivery attempt")
    return None

def _refund_anomaly(d: DealView, c: Context) -> DetectedWarning | None:
    req = _first(d, E.REFUND_REQUESTED)
    if req is None:
        return None
    lo = req.at - timedelta(days=REFUND_WINDOW_DAYS)
    prior = [e for e in c.customer_events
             if e.type == E.REFUND_REQUESTED and lo <= e.at < req.at]
    if not prior:
        return None
    return DetectedWarning(W.REFUND_ANOMALY, req.at,
                           f"{len(prior)} earlier refund request(s) in {REFUND_WINDOW_DAYS} days")


def _cancellation_abuse(d: DealView, c: Context) -> DetectedWarning | None:
    req = _first(d, E.CANCELLATION_REQUESTED)
    if req is None:
        return None
    lo = req.at - timedelta(days=CANCEL_WINDOW_DAYS)
    prior = [e for e in c.customer_events
             if e.type == E.CANCELLATION_REQUESTED and lo <= e.at < req.at]
    if not prior:
        return None
    return DetectedWarning(W.CANCELLATION_ABUSE, req.at,
                           f"{len(prior)} earlier cancellation(s) in {CANCEL_WINDOW_DAYS} days")


def _fraud_signal(d: DealView, c: Context) -> DetectedWarning | None:
    if c.phone_peers < 1:
        return None
    return DetectedWarning(W.FRAUD_SIGNAL, d.created_at,
                           f"phone shared with {c.phone_peers} earlier account(s)")


RULES = (
    _store_not_accepting,
    _packing_delay,
    _dispatch_delay,
    _delivery_delay,
    _delivery_stuck,
    _rto_risk,
    _refund_anomaly,
    _cancellation_abuse,
    _fraud_signal,
)


def detect(d: DealView, c: Context) -> list[DetectedWarning]:
    found = []
    for rule in RULES:
        w = rule(d, c)
        if w is not None:
            found.append(w)
    return found