"""
Read-only queries over the warning tables (Step 3).

Used by the warnings API. Nothing here reads synthetic_scenario or any other
generator field. Outcomes are observed after the fact, and every output names
the outcome it is measured against.

Recall is not computed here. The warning table holds fired warnings only, and
recall needs the count of problems that were never warned. scripts.phase2_report
computes recall.
"""
from __future__ import annotations

from datetime import datetime, timezone
from statistics import median

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.lifecycle.models import (
    DealWarning,
    LifecycleDeal,
    WarningOutcome,
    WarningType,
)

# The outcome each warning type is measured against. Matches OUTCOMES in
# app/lifecycle/evaluation.py and the row labels in scripts/phase2_report.py.
OUTCOME_LABEL = {
    WarningType.STORE_NOT_ACCEPTING: "store-caused late",
    WarningType.PACKING_DELAY: "store-caused late",
    WarningType.DISPATCH_DELAY: "store-caused late",
    WarningType.DELIVERY_DELAY: "carrier-caused late",
    WarningType.DELIVERY_STUCK: "never attempted",
    WarningType.RTO_RISK: "returned to store",
    WarningType.REFUND_ANOMALY: "proxy: RF-08 refund paid",
    WarningType.CANCELLATION_ABUSE: "proxy: pre-dispatch cancel",
    WarningType.FRAUD_SIGNAL: "proxy: refund kept goods",
}

# Actor response is not measured for any warning (decision 18, Phase 1-3).
ACTOR_RESPONSE = "not measured"


def _utc(dt: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes. All stored values are UTC."""
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _lead_hours(issued: datetime, problem_at: datetime | None) -> float | None:
    """Lead time only when the warning came before the problem, as in phase2_report."""
    if problem_at is None:
        return None
    seconds = (_utc(problem_at) - _utc(issued)).total_seconds()
    return seconds / 3600 if seconds > 0 else None


def _warning_row(w: DealWarning, o: WarningOutcome) -> dict:
    return {
        "id": w.id,
        "deal_id": w.deal_id,
        "warning_type": w.warning_type.value,
        "outcome_label": OUTCOME_LABEL[w.warning_type],
        "recipient": w.recipient,
        "issued_at_utc": _utc(w.issued_at_utc),
        "reason": w.reason,
        "problem_observed": o.problem_occurred,
        "problem_at_utc": _utc(o.problem_occurred_at_utc),
        "lead_hours": _lead_hours(w.issued_at_utc, o.problem_occurred_at_utc),
        "actor_response": ACTOR_RESPONSE,
    }


def warning_summary(db: Session) -> list[dict]:
    """One row per warning type, ordered by fires. Precision is the share of
    fires whose outcome was a problem. Median lead uses caught-early fires only."""
    rows = db.execute(
        select(
            DealWarning.warning_type,
            DealWarning.issued_at_utc,
            WarningOutcome.problem_occurred,
            WarningOutcome.problem_occurred_at_utc,
        ).join(WarningOutcome, WarningOutcome.warning_id == DealWarning.id)
    ).all()

    acc = {
        wt: {"fires": 0, "problem_observed": 0, "caught_early": 0, "leads": []}
        for wt in WarningType
    }
    for wtype, issued, problem, problem_at in rows:
        a = acc[wtype]
        a["fires"] += 1
        if problem:
            a["problem_observed"] += 1
        lead = _lead_hours(issued, problem_at)
        if lead is not None:
            a["caught_early"] += 1
            a["leads"].append(lead)

    out = []
    for wt, a in acc.items():
        fires = a["fires"]
        out.append({
            "warning_type": wt.value,
            "outcome_label": OUTCOME_LABEL[wt],
            "fires": fires,
            "problem_observed": a["problem_observed"],
            "precision": a["problem_observed"] / fires if fires else None,
            "caught_early": a["caught_early"],
            "median_lead_hours": median(a["leads"]) if a["leads"] else None,
            "actor_response": ACTOR_RESPONSE,
        })
    return sorted(out, key=lambda r: -r["fires"])


def list_warnings(
    db: Session,
    warning_type: WarningType | None = None,
    problem_observed: bool | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict], int]:
    """Newest first. Returns (items, total matching)."""
    base = select(DealWarning, WarningOutcome).join(
        WarningOutcome, WarningOutcome.warning_id == DealWarning.id
    )
    if warning_type is not None:
        base = base.where(DealWarning.warning_type == warning_type)
    if problem_observed is not None:
        base = base.where(WarningOutcome.problem_occurred == problem_observed)

    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.execute(
        base.order_by(DealWarning.issued_at_utc.desc(), DealWarning.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [_warning_row(w, o) for w, o in rows], total


def get_warning(db: Session, warning_id: int) -> dict | None:
    """One warning, its outcome, and the deal's commercial fields.
    Returns None if the warning does not exist."""
    row = db.execute(
        select(DealWarning, WarningOutcome)
        .join(WarningOutcome, WarningOutcome.warning_id == DealWarning.id)
        .where(DealWarning.id == warning_id)
    ).first()
    if row is None:
        return None
    w, o = row

    deal = db.execute(
        select(
            LifecycleDeal.id,
            LifecycleDeal.customer_id,
            LifecycleDeal.store_id,
            LifecycleDeal.amount_sar,
            LifecycleDeal.created_at_utc,
            LifecycleDeal.promised_delivery_at_utc,
            LifecycleDeal.closed_at_utc,
        ).where(LifecycleDeal.id == w.deal_id)
    ).one()

    result = _warning_row(w, o)
    result["deal"] = {
        "id": deal.id,
        "customer_id": deal.customer_id,
        "store_id": deal.store_id,
        "amount_sar": float(deal.amount_sar),
        "created_at_utc": _utc(deal.created_at_utc),
        "promised_delivery_at_utc": _utc(deal.promised_delivery_at_utc),
        "closed_at_utc": _utc(deal.closed_at_utc),
    }
    return result