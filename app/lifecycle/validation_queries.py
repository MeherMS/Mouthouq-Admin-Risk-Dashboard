"""
Internal validation queries. Read-only.

These results include synthetic_scenario, the generator's answer key.
They are served only by the /validation router. /warnings and the customer
and store endpoints never return these fields.

EXPECTED_WARNING is design intent, not a measurement. It records which rule
each scenario is meant to trigger. It needs product sign-off before anyone
treats the hit rates as results.
"""
from __future__ import annotations

from collections import defaultdict

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.lifecycle.models import DealWarning, LifecycleDeal, WarningOutcome, WarningType

UNLABELLED = "unlabelled"

# Scenario names from the phase 1 to 3 document, section 5.2.
# None = no rule is expected to fire for this scenario.
EXPECTED_WARNING: dict[str, WarningType | None] = {
    "happy_path": None,
    "store_delay": WarningType.STORE_NOT_ACCEPTING,
    "store_packing_delay": WarningType.PACKING_DELAY,
    "store_dispatch_delay": WarningType.DISPATCH_DELAY,
    "delivery_delay": WarningType.DELIVERY_DELAY,
    "past_due_refund": WarningType.DELIVERY_STUCK,
    "rto_07_lost": WarningType.DELIVERY_STUCK,
    "cancel_before_dispatch": None,
    "cancel_abuse": WarningType.CANCELLATION_ABUSE,
    "cancel_after_dispatch": None,
    "rto_01_refused": WarningType.RTO_RISK,
    "rto_02_unavailable": WarningType.RTO_RISK,
    "rto_03_address": WarningType.RTO_RISK,
    "rto_05_carrier": None,       # no rule for carrier-caused returns
    "rto_06_store_claim": None,   # RTO-06 has no rule yet (roadmap section 3)
    "rf_01_mismatch": None,
    "rf_05_damaged": None,
    "rf_07_goodwill": None,
    "rf_08_post_delivery": WarningType.REFUND_ANOMALY,
    "fraud_ring_phone": WarningType.FRAUD_SIGNAL,
    "fraud_cancel_burst": None,   # no rule for cancellation bursts
    "fraud_high_value_new": None,
    "fraud_store_collusion": None,
}


def scenario_validation(db: Session) -> list[dict]:
    """
    One row per scenario, ordered by deal count.
    expected_hit_rate: share of the scenario's deals that received the expected
    warning type at any time. Timing is not checked here.
    """
    scen = func.coalesce(LifecycleDeal.synthetic_scenario, UNLABELLED)

    deal_counts = dict(db.execute(
        select(scen, func.count(LifecycleDeal.id)).group_by(scen)
    ).all())
    total = sum(deal_counts.values())

    any_rows = dict(db.execute(
        select(scen, func.count(func.distinct(DealWarning.deal_id)))
        .select_from(DealWarning)
        .join(LifecycleDeal, LifecycleDeal.id == DealWarning.deal_id)
        .group_by(scen)
    ).all())

    type_rows = db.execute(
        select(
            scen,
            DealWarning.warning_type,
            func.count(DealWarning.id),
            func.count(func.distinct(DealWarning.deal_id)),
            func.sum(case((WarningOutcome.problem_occurred.is_(True), 1), else_=0)),
        )
        .select_from(DealWarning)
        .join(LifecycleDeal, LifecycleDeal.id == DealWarning.deal_id)
        .join(WarningOutcome, WarningOutcome.warning_id == DealWarning.id)
        .group_by(scen, DealWarning.warning_type)
    ).all()

    by_scenario: dict[str, list[dict]] = defaultdict(list)
    for s, wtype, fires, deals, problems in type_rows:
        by_scenario[s].append({
            "warning_type": wtype,
            "fires": int(fires),
            "deals": int(deals),
            "problem_observed": int(problems or 0),
        })

    out = []
    for s, n in sorted(deal_counts.items(), key=lambda kv: -kv[1]):
        expected = EXPECTED_WARNING.get(s)
        types = sorted(by_scenario.get(s, []), key=lambda t: -t["fires"])
        expected_deals = next(
            (t["deals"] for t in types if expected is not None and t["warning_type"] == expected),
            0,
        )
        any_deals = any_rows.get(s, 0)
        out.append({
            "scenario": s,
            "mapped": s in EXPECTED_WARNING,
            "deals": n,
            "share": n / total if total else 0.0,
            "expected_warning": expected,
            "expected_hit_rate": expected_deals / n if expected is not None and n else None,
            "deals_any_warning": any_deals,
            "any_warning_rate": any_deals / n if n else 0.0,
            "warnings": types,
        })
    return out