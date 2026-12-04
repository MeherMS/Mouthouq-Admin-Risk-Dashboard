"""
Outcomes and metrics for the rules detector (Step 5).

Outcomes are observed events, not generator labels. A warning is "caught early"
if it fired before the problem's deadline or occurrence time.

Lateness is split by cause. This is a design choice, not a measured fact:
- store-caused: the order was late and handover to the carrier came after the
  promise's processing allowance (PROMISE_PROCESSING_MIN, carrier business minutes
  from order). Dispatch-day waits count here, because they push handover past it.
- carrier-caused: the order was late and handover met the allowance.

Store rules are scored against store-caused lateness.
delivery_delay is scored against carrier-caused lateness.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from statistics import median

from app.lifecycle import generator_config as cfg
from app.lifecycle.business_calendar import CARRIER_SCHEDULE, add_business_minutes
from app.lifecycle.detector import Context, DealView, detect
from app.lifecycle.events import EventType as E
from app.lifecycle.models import ActorType, WarningType as W


@dataclass(frozen=True)
class Outcome:
    problem: bool
    problem_at: datetime | None


NO = Outcome(False, None)


def _cancelled(d: DealView) -> bool:
    return any(e.type in (E.CANCELLED_BEFORE_DISPATCH, E.CANCELLED_AFTER_DISPATCH)
               for e in d.events)


def _carrier_delivered_at(d: DealView) -> datetime | None:
    for e in d.events:
        if e.type == E.DELIVERED and e.actor == ActorType.CARRIER:
            return e.at
    return None


def _handed_at(d: DealView) -> datetime | None:
    return next((e.at for e in d.events if e.type == E.HANDED_TO_CARRIER), None)


def _handover_deadline(d: DealView) -> datetime:
    """Latest handover that keeps the store within the promise's processing allowance."""
    return add_business_minutes(d.created_at, cfg.PROMISE_PROCESSING_MIN, CARRIER_SCHEDULE)


def _promise_missed(d: DealView) -> Outcome:
    """Late or never delivered, for a deal the customer did not cancel. Deadline = promise."""
    if _cancelled(d):
        return NO
    delivered = _carrier_delivered_at(d)
    if delivered is None or delivered > d.promised_at:
        return Outcome(True, d.promised_at)
    return NO


def _lateness_by_cause(d: DealView, store_caused: bool) -> Outcome:
    late = _promise_missed(d)
    if not late.problem:
        return NO
    handed = _handed_at(d)
    # Never handed over counts as store-caused: the parcel never left the store.
    handover_late = handed is None or handed > _handover_deadline(d)
    if handover_late == store_caused:
        return Outcome(True, d.promised_at)
    return NO


def _store_caused_late(d: DealView) -> Outcome:
    return _lateness_by_cause(d, store_caused=True)


def _carrier_caused_late(d: DealView) -> Outcome:
    return _lateness_by_cause(d, store_caused=False)


def _never_attempted(d: DealView) -> Outcome:
    """Silent parcel: not cancelled, never reached a delivery attempt.
    Covers past-due parcels and lost parcels. Deadline = promise."""
    if _cancelled(d):
        return NO
    if any(e.type == E.DELIVERY_ATTEMPTED for e in d.events):
        return NO
    return Outcome(True, d.promised_at)


def _rto(d: DealView) -> Outcome:
    if _carrier_delivered_at(d) is not None:
        return NO
    ret = next((e.at for e in d.events if e.type == E.RETURNED_TO_STORE), None)
    return Outcome(True, ret) if ret is not None else NO


def _rf08_paid(d: DealView) -> Outcome:
    """Proxy: a no-defect (RF-08) refund was actually paid out."""
    ini = next((e for e in d.events if e.type == E.REFUND_INITIATED
                and (e.payload or {}).get("refund_type") == "RF-08"), None)
    return Outcome(True, ini.at) if ini is not None else NO


def _pre_dispatch_cancel(d: DealView) -> Outcome:
    """Proxy: the customer cancelled before dispatch (pays the lower fee)."""
    e = next((e for e in d.events if e.type == E.CANCELLED_BEFORE_DISPATCH), None)
    return Outcome(True, e.at) if e is not None else NO


def _full_refund_kept_goods(d: DealView) -> Outcome:
    """Proxy: goods were delivered and the customer was refunded in full."""
    if _carrier_delivered_at(d) is None:
        return NO
    paid = [e for e in d.events if e.type == E.REFUND_COMPLETED]
    total = sum((Decimal((e.payload or {}).get("amount_sar", "0")) for e in paid), Decimal("0"))
    if paid and total >= d.amount:
        return Outcome(True, paid[-1].at)
    return NO


OUTCOMES = {
    W.STORE_NOT_ACCEPTING: _store_caused_late,
    W.PACKING_DELAY: _store_caused_late,
    W.DISPATCH_DELAY: _store_caused_late,
    W.DELIVERY_DELAY: _carrier_caused_late,
    W.DELIVERY_STUCK: _never_attempted,
    W.RTO_RISK: _rto,
    W.REFUND_ANOMALY: _rf08_paid,
    W.CANCELLATION_ABUSE: _pre_dispatch_cancel,
    W.FRAUD_SIGNAL: _full_refund_kept_goods,
}


@dataclass
class TypeMetrics:
    fires: int = 0
    fires_on_problem: int = 0
    problems: int = 0
    caught_early: int = 0
    happy_fires: int = 0
    lead_hours: list[float] = field(default_factory=list)

    @property
    def precision(self) -> float | None:
        return self.fires_on_problem / self.fires if self.fires else None

    @property
    def recall(self) -> float | None:
        return self.caught_early / self.problems if self.problems else None

    @property
    def median_lead(self) -> float | None:
        return median(self.lead_hours) if self.lead_hours else None


@dataclass
class EvalResult:
    metrics: dict
    n_deals: int
    n_happy: int


def evaluate(items) -> EvalResult:
    """items: iterable of (DealView, Context, scenario_label).
    The scenario label is used only to count happy-path false positives."""
    metrics = {w: TypeMetrics() for w in OUTCOMES}
    n_deals = n_happy = 0
    for d, ctx, scenario in items:
        n_deals += 1
        is_happy = scenario == "happy_path"
        n_happy += is_happy
        fired = {w.warning_type: w for w in detect(d, ctx)}
        for wtype, outcome_fn in OUTCOMES.items():
            m = metrics[wtype]
            out = outcome_fn(d)
            if out.problem:
                m.problems += 1
            w = fired.get(wtype)
            if w is None:
                continue
            m.fires += 1
            if is_happy:
                m.happy_fires += 1
            if out.problem:
                m.fires_on_problem += 1
                if w.fire_at < out.problem_at:
                    m.caught_early += 1
                    m.lead_hours.append((out.problem_at - w.fire_at).total_seconds() / 3600)
    return EvalResult(metrics=metrics, n_deals=n_deals, n_happy=n_happy)