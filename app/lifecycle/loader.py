"""
Builds detector inputs from the lifecycle database.

The detector receives only DealView and Context. The LifecycleDeal row is
returned alongside them so that evaluation and diagnostics can read the
synthetic scenario label. The detector never receives it.
"""
from collections import defaultdict
from datetime import timezone

from app.lifecycle.detector import Context, DealView, Ev
from app.lifecycle.models import EventLog, LifecycleDeal
from app.models import Customer


def _utc(dt):
    """SQLite returns naive datetimes. The stored values are UTC."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def load_items(session):
    """Returns a list of (LifecycleDeal row, DealView, Context)."""
    customers = {c.id: (c.phone, _utc(c.created_at)) for c in session.query(Customer).all()}
    deals = (
        session.query(LifecycleDeal)
        .filter(LifecycleDeal.promised_delivery_at_utc.isnot(None))
        .all()
    )

    events_by_deal = defaultdict(list)
    for e in session.query(EventLog).order_by(EventLog.occurred_at_utc).all():
        events_by_deal[e.deal_id].append(
            Ev(e.event_type, e.actor, _utc(e.occurred_at_utc), e.payload or {})
        )

    views = {}
    for d in deals:
        views[d.id] = (
            d,
            DealView(
                deal_id=d.id,
                customer_id=d.customer_id,
                store_id=d.store_id,
                created_at=_utc(d.created_at_utc),
                promised_at=_utc(d.promised_delivery_at_utc),
                amount=d.amount_sar,
                events=tuple(events_by_deal[d.id]),
            ),
        )

    by_phone = defaultdict(list)
    for cid, (phone, created) in customers.items():
        by_phone[phone].append((cid, created))

    cust_events = defaultdict(list)
    for deal_id, (d, view) in views.items():
        for ev in view.events:
            cust_events[d.customer_id].append((deal_id, ev))

    items = []
    for deal_id, (d, view) in views.items():
        phone, _ = customers[d.customer_id]
        peers = sum(
            1 for cid, cr in by_phone[phone]
            if cid != d.customer_id and cr <= view.created_at
        )
        others = tuple(ev for did, ev in cust_events[d.customer_id] if did != deal_id)
        items.append((d, view, Context(phone_peers=peers, customer_events=others)))
    return items