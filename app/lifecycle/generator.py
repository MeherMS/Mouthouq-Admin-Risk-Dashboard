"""
Physical-delivery lifecycle generator (roadmap v2, sections 5 to 7).

Step 4a: happy path.
Step 4b: delays, cancellations, RTO types, refund types.
Step 4c: carrier ETA with a revision on delayed parcels, store delay that
causes lateness, and four fraud scenarios.

Pure functions with no database access, so they can be tested directly.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal


import numpy as np


from app.lifecycle import generator_config as cfg
from app.lifecycle.business_calendar import (
    CARRIER_SCHEDULE,
    RIYADH,
    STORE_SCHEDULE,
    add_business_minutes,
    dispatch_day_for,
    open_window,
    to_riyadh,
)
from app.lifecycle.events import EventType
from app.lifecycle.models import ActorType

UTC = timezone.utc
CENT = Decimal("0.01")


# ---------- Output records ----------

@dataclass
class EventSpec:
    event_type: EventType
    actor: ActorType
    source: str
    occurred_at_utc: datetime
    payload: dict | None = None


@dataclass
class DealSpec:
    customer_id: int
    store_id: int
    amount_sar: Decimal
    created_at_utc: datetime
    promised_delivery_at_utc: datetime
    grace_period_hours: int
    cancel_fee_before_dispatch_pct: Decimal
    cancel_fee_after_dispatch_pct: Decimal
    closed_at_utc: datetime
    synthetic_scenario: str
    events: list[EventSpec] = field(default_factory=list)


# ---------- Sampling ----------

def sample_amount(rng: np.random.Generator, median: float | None = None) -> Decimal:
    m = cfg.AMOUNT_MEDIAN_SAR if median is None else median
    raw = rng.lognormal(mean=math.log(m), sigma=cfg.AMOUNT_SIGMA)
    return Decimal(str(raw)).quantize(CENT, rounding=ROUND_HALF_UP)


def sample_created_at(
    rng: np.random.Generator,
    customer_created_utc: datetime,
    window_start: datetime,
    window_end: datetime,
) -> datetime | None:
    """Uniform time between the later of signup and window start, and window end.
    Returns None if the customer signed up after the window closed."""
    lo = max(customer_created_utc, window_start)
    span = (window_end - lo).total_seconds()
    if span <= 0:
        return None
    return lo + timedelta(seconds=float(rng.uniform(0, span)))


def sample_new_account_created(
    rng: np.random.Generator,
    customer_created_utc: datetime,
    window_start: datetime,
    window_end: datetime,
) -> datetime | None:
    """A deal within NEW_ACCOUNT_DAYS of signup. None if it falls outside the window."""
    created = customer_created_utc + timedelta(
        days=float(rng.uniform(0, cfg.NEW_ACCOUNT_DAYS))
    )
    if created < window_start or created > window_end:
        return None
    return created


def transit_days(origin_city: str | None, dest_city: str | None) -> int:
    if origin_city and dest_city and origin_city == dest_city:
        return cfg.SAME_CITY_TRANSIT_DAYS
    return cfg.CROSS_CITY_TRANSIT_DAYS


def _store_minutes(rng: np.random.Generator, median: float) -> float:
    return float(rng.lognormal(mean=math.log(median), sigma=cfg.TIME_SIGMA))


# ---------- Small helpers ----------

def _m(minutes: float) -> timedelta:
    return timedelta(minutes=minutes)

def _biz(base: datetime, minutes: float, schedule) -> datetime:
    """Offset from base in open business minutes, so the event lands inside hours."""
    return add_business_minutes(base, minutes, schedule)


def _ev(event_type, actor, source, at, payload=None) -> EventSpec:
    return EventSpec(event_type, actor, source, at, payload)


def _share(amount: Decimal, pct: float) -> Decimal:
    return (amount * Decimal(str(pct)) / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)


def _between(rng: np.random.Generator, lo: datetime, hi: datetime) -> datetime:
    if hi <= lo:
        return lo
    return lo + timedelta(seconds=float(rng.uniform(0, (hi - lo).total_seconds())))


def _hours_after(rng: np.random.Generator, start: datetime, lo_h: float, hi_h: float) -> datetime:
    return start + timedelta(hours=float(rng.uniform(lo_h, hi_h)))


def _eta_noise(rng: np.random.Generator) -> timedelta:
    return timedelta(minutes=float(rng.uniform(-cfg.ETA_NOISE_MINUTES, cfg.ETA_NOISE_MINUTES)))


def _returned_at(fail_at: datetime) -> datetime:
    return add_business_minutes(fail_at, cfg.RETURN_DELAY_MINUTES, CARRIER_SCHEDULE)


# ---------- Timeline ----------

@dataclass
class _Timeline:
    created: datetime
    accepted: datetime
    pack_start: datetime
    packed: datetime
    dispatched: datetime
    handed: datetime
    arrival: datetime
    out_for_delivery: datetime
    out_eta: datetime               # carrier's ETA shown on out_for_delivery
    eta_initial: datetime           # carrier's ETA at handover (normal transit + noise)
    revision_at: datetime | None    # when a delay is noticed (delivery_delay only)
    eta_revised: datetime | None    # revised ETA at revision_at (delivery_delay only)
    scan_times: list                # carrier scans between handover and out-for-delivery
    promised: datetime

def _plan(
    rng: np.random.Generator,
    scenario: str,
    created: datetime,
    store_city: str | None,
    customer_city: str | None,
) -> _Timeline:
    base_transit = transit_days(store_city, customer_city) * cfg.MINUTES_PER_TRANSIT_DAY

    # Promise given at order time, in carrier business minutes.
    promised = add_business_minutes(
        created,
        cfg.PROMISE_PROCESSING_MIN + base_transit + cfg.PROMISE_BUFFER_MIN,
        CARRIER_SCHEDULE,
    )

    # Store side, in store business minutes.
    store_factor = cfg.STORE_DELAY_FACTOR if scenario == "store_delay" else 1.0
    store_extra = cfg.STORE_DELAY_EXTRA_MIN if scenario == "store_delay" else 0
    accepted = add_business_minutes(
        created,
        _store_minutes(rng, cfg.ACCEPT_MEDIAN_MIN) * store_factor + store_extra,
        STORE_SCHEDULE,
    )
    pack_extra = cfg.PACK_DELAY_EXTRA_MIN if scenario == "store_packing_delay" else 0
    pack_start = add_business_minutes(
        accepted, cfg.PACK_START_MIN + pack_extra, STORE_SCHEDULE
    )
    packed = add_business_minutes(
        pack_start, _store_minutes(rng, cfg.PACK_MEDIAN_MIN), STORE_SCHEDULE
    )

    # Dispatch. Normally same day if packed before the cutoff, otherwise the
    # next dispatch day. In store_dispatch_delay the store misses the cutoff on
    # purpose and holds the parcel to the next dispatch day.
    packed_date = to_riyadh(packed).date()
    dispatch_day = dispatch_day_for(packed, STORE_SCHEDULE)
    if scenario == "store_dispatch_delay":
        next_midnight = datetime.combine(
            packed_date + timedelta(days=1), time(0, 0), tzinfo=RIYADH
        ).astimezone(UTC)
        dispatch_day = dispatch_day_for(next_midnight, STORE_SCHEDULE)

    if dispatch_day == packed_date:
        # Stay inside today's opening hours. Ramadan closes at 15:00, before the
        # 16:00 cutoff, so a parcel packed just before close must not roll forward.
        _, close = open_window(packed_date, STORE_SCHEDULE)
        candidate = packed + _m(1)
        dispatched = candidate if candidate < close.astimezone(UTC) else packed
    else:
        opens, _ = open_window(dispatch_day, STORE_SCHEDULE)
        dispatched = opens.astimezone(UTC) + _m(30)
    handed = _biz(dispatched, 30, CARRIER_SCHEDULE)

    # Carrier side, in carrier business minutes.
    factor = float(rng.uniform(cfg.TRANSIT_NOISE_LOW, cfg.TRANSIT_NOISE_HIGH))
    if scenario == "delivery_delay":
        factor *= cfg.DELAY_TRANSIT_FACTOR
    transit_minutes = base_transit * factor
    arrival = add_business_minutes(handed, transit_minutes, CARRIER_SCHEDULE)
    out_for_delivery = add_business_minutes(
        handed, max(0.0, transit_minutes - 60), CARRIER_SCHEDULE
    )
    out_eta = arrival + _eta_noise(rng)

    # ETA at handover is an estimate: normal transit plus noise.
    estimate_minutes = max(60.0, base_transit + float(
        rng.uniform(-cfg.ETA_NOISE_MINUTES, cfg.ETA_NOISE_MINUTES)
    ))
    eta_initial = add_business_minutes(handed, estimate_minutes, CARRIER_SCHEDULE)

    # Delayed parcels get an ETA revision partway through transit.
    revision_at = None
    eta_revised = None
    if scenario == "delivery_delay":
        revision_at = add_business_minutes(
            handed, transit_minutes * cfg.ETA_REVISION_FRACTION, CARRIER_SCHEDULE
        )
        eta_revised = arrival + _eta_noise(rng)

    # Carrier scans between handover and out-for-delivery. No random draws.
    scan_times = []
    k = 1
    while k * cfg.CARRIER_SCAN_INTERVAL_MIN < max(0.0, transit_minutes - 60):
        scan_times.append(
            add_business_minutes(handed, k * cfg.CARRIER_SCAN_INTERVAL_MIN, CARRIER_SCHEDULE)
        )
        k += 1

    return _Timeline(
        created=created,
        accepted=accepted,
        pack_start=pack_start,
        packed=packed,
        dispatched=dispatched,
        handed=handed,
        arrival=arrival,
        out_for_delivery=out_for_delivery,
        out_eta=out_eta,
        eta_initial=eta_initial,
        revision_at=revision_at,
        eta_revised=eta_revised,
        scan_times=scan_times,
        promised=promised,
    )
# ---------- Event building blocks ----------

def _store_and_order(t: _Timeline) -> list[EventSpec]:
    return [
        _ev(EventType.ORDER_CREATED, ActorType.CUSTOMER, "app", t.created),
        _ev(EventType.PAYMENT_AUTHORIZED, ActorType.PLATFORM, "payments", t.created + _m(1)),
        _ev(EventType.STORE_ACCEPTED, ActorType.STORE, "store_app", t.accepted),
        _ev(EventType.STOCK_CONFIRMED, ActorType.STORE, "store_app",
            _biz(t.accepted, 1, STORE_SCHEDULE)),
        _ev(EventType.PACKING_STARTED, ActorType.STORE, "store_app", t.pack_start),
        _ev(EventType.PACKED, ActorType.STORE, "store_app", t.packed),
        _ev(EventType.DISPATCHED, ActorType.STORE, "store_app", t.dispatched),
        _ev(EventType.HANDED_TO_CARRIER, ActorType.CARRIER, "carrier_api", t.handed),
    ]


def _in_transit(t: _Timeline) -> list[EventSpec]:
    events = [
        _ev(EventType.IN_TRANSIT, ActorType.CARRIER, "carrier_api",
            _biz(t.handed, 60, CARRIER_SCHEDULE), {"eta_utc": t.eta_initial.isoformat()}),
    ]
    if t.revision_at is not None:
        events.append(
            _ev(EventType.IN_TRANSIT, ActorType.CARRIER, "carrier_api",
                t.revision_at,
                {"eta_utc": t.eta_revised.isoformat(), "eta_revision": True})
        )
    return events


def _out_for_delivery(t: _Timeline) -> list[EventSpec]:
    return [
        _ev(EventType.OUT_FOR_DELIVERY, ActorType.CARRIER, "carrier_api",
            t.out_for_delivery, {"eta_utc": t.out_eta.isoformat()}),
    ]

def _scans(t: _Timeline) -> list[EventSpec]:
    events = []
    for at in t.scan_times:
        if t.revision_at is not None and at >= t.revision_at:
            eta = t.eta_revised
        else:
            eta = t.eta_initial
        events.append(
            _ev(EventType.IN_TRANSIT, ActorType.CARRIER, "carrier_api", at,
                {"eta_utc": eta.isoformat(), "scan": True})
        )
    return events


def _base(t: _Timeline) -> list[EventSpec]:
    return _store_and_order(t) + _in_transit(t) + _scans(t) + _out_for_delivery(t)

def _delivered_at(t: _Timeline) -> datetime:
    return _biz(t.arrival, 10, CARRIER_SCHEDULE)


def _delivered(t: _Timeline) -> list[EventSpec]:
    return [
        _ev(EventType.DELIVERY_ATTEMPTED, ActorType.CARRIER, "carrier_api", t.arrival),
        _ev(EventType.DELIVERED, ActorType.CARRIER, "carrier_api", _delivered_at(t)),
    ]


def _confirm(t: _Timeline) -> EventSpec:
    return _ev(EventType.DELIVERY_CONFIRMED, ActorType.CUSTOMER, "app",
               _delivered_at(t) + _m(120))


def _failed_attempt(at: datetime, reason: str) -> list[EventSpec]:
    return [
        _ev(EventType.DELIVERY_ATTEMPTED, ActorType.CARRIER, "carrier_api", at),
        _ev(EventType.DELIVERY_FAILED, ActorType.CARRIER, "carrier_api",
            _biz(at, 5, CARRIER_SCHEDULE), {"reason": reason}),
    ]

def _returned_event(r: datetime) -> EventSpec:
    return _ev(EventType.RETURNED_TO_STORE, ActorType.CARRIER, "carrier_api", r)


def _refund(at: datetime, refund_type: str, amount: Decimal, reason: str) -> list[EventSpec]:
    return [
        _ev(EventType.REFUND_REQUESTED, ActorType.CUSTOMER, "app", at,
            {"refund_type": refund_type, "reason": reason}),
        _ev(EventType.REFUND_INITIATED, ActorType.PLATFORM, "payments", at + _m(5),
            {"refund_type": refund_type, "amount_sar": str(amount)}),
        _ev(EventType.REFUND_COMPLETED, ActorType.PLATFORM, "payments",
            at + timedelta(hours=cfg.REFUND_SETTLE_HOURS),
            {"refund_type": refund_type, "amount_sar": str(amount)}),
    ]


def _return_flow(fail_at: datetime, amount: Decimal, reason: str) -> list[EventSpec]:
    """Return to store, then RF-06 refund minus the return shipping fee."""
    r = _returned_at(fail_at)
    refund_amount = amount - _share(amount, cfg.RETURN_SHIPPING_FEE_PCT)
    return [_returned_event(r)] + _refund(r, "RF-06", refund_amount, reason)


def _cancel(cut: datetime, amount: Decimal, *, after_dispatch: bool) -> list[EventSpec]:
    pct = (cfg.CANCEL_FEE_AFTER_DISPATCH_PCT if after_dispatch
           else cfg.CANCEL_FEE_BEFORE_DISPATCH_PCT)
    fee = _share(amount, pct)
    done = (EventType.CANCELLED_AFTER_DISPATCH if after_dispatch
            else EventType.CANCELLED_BEFORE_DISPATCH)
    return [
        _ev(EventType.CANCELLATION_REQUESTED, ActorType.CUSTOMER, "app", cut),
        _ev(done, ActorType.PLATFORM, "platform", cut + _m(1)),
        _ev(EventType.FEE_CHARGED, ActorType.PLATFORM, "payments", cut + _m(2),
            {"amount_sar": str(fee), "pct": pct}),
    ]


def _cancelled_before_dispatch(
    t: _Timeline, cut: datetime, amount: Decimal
) -> list[EventSpec]:
    kept = [e for e in _store_and_order(t) if e.occurred_at_utc < cut]
    refund_amount = amount - _share(amount, cfg.CANCEL_FEE_BEFORE_DISPATCH_PCT)
    return (
        kept
        + _cancel(cut, amount, after_dispatch=False)
        + _refund(cut + _m(3), "RF-04", refund_amount, "cancelled_before_dispatch")
    )


# ---------- Scenario builders ----------
# Each takes (rng, timeline, amount) and returns the event list (unsorted).

def _b_happy(rng, t, amount):
    return _base(t) + _delivered(t) + [_confirm(t)]


def _b_past_due(rng, t, amount):
    # Carrier never moves the parcel. The customer is refunded after promise + grace.
    cut = t.promised + timedelta(hours=cfg.GRACE_PERIOD_HOURS + cfg.PAST_DUE_EXTRA_HOURS)
    return _store_and_order(t) + _in_transit(t) + _refund(cut, "RF-02", amount, "past_due")


def _b_cancel_before(rng, t, amount):
    cut = _between(rng, t.created + _m(5), t.dispatched - _m(1))
    return _cancelled_before_dispatch(t, cut, amount)


def _b_cancel_abuse(rng, t, amount):
    # Cancel just before dispatch, to pay the lower before-dispatch fee.
    cut = max(t.created + _m(10), t.dispatched - _m(float(rng.uniform(5, 30))))
    cut = min(cut, t.dispatched - _m(1))
    return _cancelled_before_dispatch(t, cut, amount)


def _b_cancel_after(rng, t, amount):
    # Cancel after handover to the carrier. The parcel is returned (RTO-04).
    cut = _between(rng, t.handed + _m(5), t.handed + _m(30))
    r = _returned_at(cut + _m(5))
    refund_amount = amount - _share(amount, cfg.CANCEL_FEE_AFTER_DISPATCH_PCT)
    return (
        _store_and_order(t)
        + _cancel(cut, amount, after_dispatch=True)
        + [_returned_event(r)]
        + _refund(r, "RF-03", refund_amount, "cancelled_after_dispatch")
    )


def _b_rto_refused(rng, t, amount):
    return (_base(t)
            + _failed_attempt(t.arrival, "refused_by_customer")
            + _return_flow(t.arrival + _m(5), amount, "refused_by_customer"))


def _b_rto_unavailable(rng, t, amount):
    first = t.arrival
    second = add_business_minutes(first, cfg.MINUTES_PER_TRANSIT_DAY, CARRIER_SCHEDULE)
    return (_base(t)
            + _failed_attempt(first, "recipient_unavailable")
            + _failed_attempt(second, "recipient_unavailable")
            + _return_flow(second + _m(5), amount, "unavailable_after_two_attempts"))


def _b_rto_address(rng, t, amount):
    return (_base(t)
            + _failed_attempt(t.arrival, "address_not_found")
            + _return_flow(t.arrival + _m(5), amount, "address_not_found"))


def _b_rto_carrier(rng, t, amount):
    return (_base(t)
            + _failed_attempt(t.arrival, "carrier_damage")
            + _return_flow(t.arrival + _m(5), amount, "carrier_damage"))


def _b_rto_store_claim(rng, t, amount):
    # Store marks delivered one store minute after the carrier arrives.
    claim = _biz(t.arrival, 1, STORE_SCHEDULE)
    return (_base(t)
            + [_ev(EventType.DELIVERED, ActorType.STORE, "store_app", claim,
                   {"claimed": True})]
            + _failed_attempt(t.arrival, "not_delivered")
            + _return_flow(t.arrival + _m(5), amount, "store_claimed_delivered"))


def _b_rto_lost(rng, t, amount):
    # No movement after handover. Found lost two business days after arrival.
    detected = add_business_minutes(t.arrival, 2 * cfg.MINUTES_PER_TRANSIT_DAY, CARRIER_SCHEDULE)
    r = _returned_at(detected)
    return (_store_and_order(t)
            + _in_transit(t)
            + [_ev(EventType.DELIVERY_FAILED, ActorType.CARRIER, "carrier_api",
                   detected, {"reason": "lost_in_transit"}),
               _returned_event(r)]
            + _refund(r, "RF-02", amount, "lost_in_transit"))


def _b_rf_mismatch(rng, t, amount):
    req = _hours_after(rng, _delivered_at(t), 2, 48)
    return _base(t) + _delivered(t) + _refund(req, "RF-01", amount, "product_mismatch")


def _b_rf_damaged(rng, t, amount):
    req = _hours_after(rng, _delivered_at(t), 1, 24)
    partial = rng.random() < cfg.DAMAGE_PARTIAL_PROB
    refund_amount = _share(amount, cfg.DAMAGE_PARTIAL_PCT) if partial else amount
    return _base(t) + _delivered(t) + _refund(req, "RF-05", refund_amount, "damaged_on_arrival")


def _b_rf_goodwill(rng, t, amount):
    req = _hours_after(rng, _delivered_at(t), 24, 168)
    return (_base(t) + _delivered(t)
            + _refund(req, "RF-07", _share(amount, cfg.GOODWILL_PCT), "price_adjustment"))


def _b_rf_post_delivery(rng, t, amount):
    req = _hours_after(rng, _delivered_at(t), 48, 480)
    if rng.random() < cfg.POST_DELIVERY_ACCEPT_RATE:
        tail = _refund(req, "RF-08", amount, "no_defect")
    else:
        tail = [_ev(EventType.REFUND_REQUESTED, ActorType.CUSTOMER, "app", req,
                    {"refund_type": "RF-08", "reason": "no_defect", "decision": "rejected"})]
    return _base(t) + _delivered(t) + tail


# ---- Step 4c fraud builders ----

def _b_fraud_ring(rng, t, amount):
    # Shared-phone ring: receives the goods, then gets a full refund with no defect claimed.
    req = _hours_after(rng, _delivered_at(t), 48, 480)
    return _base(t) + _delivered(t) + _refund(req, "RF-08", amount, "no_defect")


def _b_fraud_high_value(rng, t, amount):
    # New account, high value: receives the goods, then claims a mismatch for a full refund.
    req = _hours_after(rng, _delivered_at(t), 2, 48)
    return _base(t) + _delivered(t) + _refund(req, "RF-01", amount, "product_mismatch")


_BUILDERS = {
    "happy_path": _b_happy,
    "store_delay": _b_happy,
    "store_packing_delay": _b_happy,
    "store_dispatch_delay": _b_happy,
    "delivery_delay": _b_happy,
    "past_due_refund": _b_past_due,
    "cancel_before_dispatch": _b_cancel_before,
    "cancel_abuse": _b_cancel_abuse,
    "cancel_after_dispatch": _b_cancel_after,
    "rto_01_refused": _b_rto_refused,
    "rto_02_unavailable": _b_rto_unavailable,
    "rto_03_address": _b_rto_address,
    "rto_05_carrier": _b_rto_carrier,
    "rto_06_store_claim": _b_rto_store_claim,
    "rto_07_lost": _b_rto_lost,
    "rf_01_mismatch": _b_rf_mismatch,
    "rf_05_damaged": _b_rf_damaged,
    "rf_07_goodwill": _b_rf_goodwill,
    "rf_08_post_delivery": _b_rf_post_delivery,
    "fraud_ring_phone": _b_fraud_ring,
    "fraud_cancel_burst": _b_cancel_abuse,
    "fraud_high_value_new": _b_fraud_high_value,
    "fraud_store_collusion": _b_rto_store_claim,
}


# ---------- Public entry point ----------

def build_physical_deal(
    rng: np.random.Generator,
    *,
    customer_id: int,
    store_id: int,
    store_city: str | None,
    customer_city: str | None,
    created_at_utc: datetime,
    amount_sar: Decimal,
    scenario: str = "happy_path",
) -> DealSpec:
    if scenario not in _BUILDERS:
        raise ValueError(f"unknown scenario: {scenario}")

    t = _plan(rng, scenario, created_at_utc, store_city, customer_city)
    events = _BUILDERS[scenario](rng, t, amount_sar)
    events.sort(key=lambda e: e.occurred_at_utc)

    return DealSpec(
        customer_id=customer_id,
        store_id=store_id,
        amount_sar=amount_sar,
        created_at_utc=created_at_utc,
        promised_delivery_at_utc=t.promised,
        grace_period_hours=cfg.GRACE_PERIOD_HOURS,
        cancel_fee_before_dispatch_pct=Decimal(str(cfg.CANCEL_FEE_BEFORE_DISPATCH_PCT)),
        cancel_fee_after_dispatch_pct=Decimal(str(cfg.CANCEL_FEE_AFTER_DISPATCH_PCT)),
        closed_at_utc=max(e.occurred_at_utc for e in events),
        synthetic_scenario=scenario,
        events=events,
    )


def is_late(spec: DealSpec) -> bool:
    """True if the carrier delivered after the promise. Deals never delivered return False."""
    delivered = next(
        (e.occurred_at_utc for e in spec.events
         if e.event_type == EventType.DELIVERED and e.actor == ActorType.CARRIER),
        None,
    )
    if delivered is None:
        return False
    return delivered > spec.promised_delivery_at_utc