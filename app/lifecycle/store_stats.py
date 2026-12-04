"""
Store statistics derived from the event log (roadmap v2, section 4, store_stats).

Descriptive only. The detector never reads this table, so these numbers cannot
leak outcomes into detection. Rates reuse the evaluation outcome definitions.

Window: deals created in the WINDOW_DAYS before as_of. A store with no deals in
the window gets no row.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import median

from app.lifecycle.business_calendar import STORE_SCHEDULE, business_minutes_between
from app.lifecycle.detector import DealView
from app.lifecycle.evaluation import OUTCOMES
from app.lifecycle.events import EventType as E
from app.lifecycle.models import ActorType, WarningType as W

WINDOW_DAYS = 90


@dataclass(frozen=True)
class StoreStatRow:
    store_id: int
    as_of_utc: datetime
    window_days: int
    deal_count: int
    acceptance_minutes_median: float | None   # store business minutes, order to acceptance
    packing_minutes_median: float | None      # store business minutes, acceptance to packing start
    delay_rate: float | None                  # share of deals late for store-caused reasons
    rto_rate: float | None                    # share of deals returned to store
    refund_rate: float | None                 # share of deals with a completed refund
    mismatch_count: int                       # store "delivered" claims (RTO-06 signal)


def _first(view: DealView, etype: E) -> datetime | None:
    return next((e.at for e in view.events if e.type == etype), None)


def _share(count: int, n: int) -> float | None:
    return count / n if n else None


def compute_store_stats(
    views: list[DealView], as_of: datetime, window_days: int = WINDOW_DAYS
) -> list[StoreStatRow]:
    lo = as_of - timedelta(days=window_days)
    by_store: dict[int, list[DealView]] = defaultdict(list)
    for view in views:
        if lo <= view.created_at <= as_of:
            by_store[view.store_id].append(view)

    rows = []
    for store_id, deals in sorted(by_store.items()):
        accept_mins, pack_mins = [], []
        for d in deals:
            accepted = _first(d, E.STORE_ACCEPTED)
            if accepted is not None:
                accept_mins.append(
                    business_minutes_between(d.created_at, accepted, STORE_SCHEDULE)
                )
                started = _first(d, E.PACKING_STARTED)
                if started is not None:
                    pack_mins.append(
                        business_minutes_between(accepted, started, STORE_SCHEDULE)
                    )

        n = len(deals)
        store_late = sum(OUTCOMES[W.STORE_NOT_ACCEPTING](d).problem for d in deals)
        returned = sum(OUTCOMES[W.RTO_RISK](d).problem for d in deals)
        refunded = sum(any(e.type == E.REFUND_COMPLETED for e in d.events) for d in deals)
        claims = sum(
            sum(1 for e in d.events if e.type == E.DELIVERED and e.actor == ActorType.STORE)
            for d in deals
        )

        rows.append(StoreStatRow(
            store_id=store_id,
            as_of_utc=as_of,
            window_days=window_days,
            deal_count=n,
            acceptance_minutes_median=median(accept_mins) if accept_mins else None,
            packing_minutes_median=median(pack_mins) if pack_mins else None,
            delay_rate=_share(store_late, n),
            rto_rate=_share(returned, n),
            refund_rate=_share(refunded, n),
            mismatch_count=claims,
        ))
    return rows


def check_consistency(view: DealView, closed_at_utc: datetime | None) -> list[str]:
    """Return a list of problems. An empty list means the deal agrees with its events."""
    issues = []

    created = _first(view, E.ORDER_CREATED)
    if created is None:
        issues.append("no order_created event")
    elif created != view.created_at:
        issues.append("created_at_utc differs from order_created event")

    if any(e.at < view.created_at for e in view.events):
        issues.append("event before order creation")

    if view.events:
        if closed_at_utc is None:
            issues.append("closed_at_utc is null")
        elif closed_at_utc != view.events[-1].at:
            issues.append("closed_at_utc differs from last event")

    if view.promised_at <= view.created_at:
        issues.append("promise is not after order creation")

    return issues