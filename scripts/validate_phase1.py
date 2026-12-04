"""
Phase 1 validation (roadmap v2, Phase 1 and section 7).

Read-only. Prints a pass/fail table and exits with code 1 if any check fails.
A failing check is a finding: thresholds are not loosened to make it pass.

PowerShell, from the project root:
    $env:DATABASE_URL = "sqlite:///./data/lifecycle_v8.db"
    python -m scripts.validate_phase1
    Remove-Item Env:DATABASE_URL
"""
import sys
from collections import Counter
from datetime import timedelta, timezone

from sqlalchemy import text

from app.db import SessionLocal
from app.lifecycle import generator_config as cfg
from app.lifecycle.business_calendar import (
    CARRIER_SCHEDULE,
    STORE_SCHEDULE,
    holiday_name,
    open_window,
    to_riyadh,
)
from app.lifecycle.evaluation import evaluate
from app.lifecycle.events import EventType as E
from app.lifecycle.loader import load_items
from app.lifecycle.models import ActorType, StoreStats
from app.lifecycle.store_stats import WINDOW_DAYS, check_consistency
from app.models import Customer, Store

RESULTS = []   # (group, name, value, rule, passed)
DETAILS = []   # extra lines printed after the table


def check(group, name, value, rule, ok):
    RESULTS.append((group, name, str(value), rule, bool(ok)))


def _utc(dt):
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _carrier_delivered(view):
    return next((e.at for e in view.events
                 if e.type == E.DELIVERED and e.actor == ActorType.CARRIER), None)


def _inside_hours(at, schedule):
    local = to_riyadh(at)
    window = open_window(local.date(), schedule)   # None on holidays and closed days
    return window is not None and window[0] <= local <= window[1]


def _late_rate(items, scenario):
    delivered = late = 0
    for row, view, _ctx in items:
        if row.synthetic_scenario != scenario:
            continue
        delivered_at = _carrier_delivered(view)
        if delivered_at is None:
            continue
        delivered += 1
        late += delivered_at > view.promised_at
    return (late / delivered if delivered else None), delivered


def _pct(x):
    return "-" if x is None else f"{x:.2%}"


def main() -> None:
    with SessionLocal() as s:
        items = load_items(s)
        stores = {st.id: (st.category, st.synthetic_profile) for st in s.query(Store).all()}
        cust_profiles = Counter(p for (p,) in s.query(Customer.synthetic_profile).all())
        store_profiles = Counter(p for (p,) in s.query(Store.synthetic_profile).all())
        triggers = {r[0] for r in s.execute(text(
            "SELECT name FROM sqlite_master WHERE type = 'trigger'"))}

        def count(sql):
            return s.execute(text(sql)).scalar()

        orphan_events = count(
            "SELECT COUNT(*) FROM event_log e LEFT JOIN lifecycle_deals d "
            "ON d.id = e.deal_id WHERE d.id IS NULL")
        orphan_deals = count(
            "SELECT COUNT(*) FROM lifecycle_deals d "
            "LEFT JOIN customers c ON c.id = d.customer_id "
            "LEFT JOIN stores st ON st.id = d.store_id "
            "WHERE c.id IS NULL OR st.id IS NULL")
        null_deals = count(
            "SELECT COUNT(*) FROM lifecycle_deals WHERE customer_id IS NULL "
            "OR store_id IS NULL OR amount_sar IS NULL OR created_at_utc IS NULL "
            "OR promised_delivery_at_utc IS NULL OR grace_period_hours IS NULL "
            "OR cancel_fee_before_dispatch_pct IS NULL "
            "OR cancel_fee_after_dispatch_pct IS NULL")

        # ---- Schema and integrity ----
        for name in ("event_log_block_update", "event_log_block_delete"):
            check("Schema", f"trigger {name} present", int(name in triggers),
                  "= 1", name in triggers)
        check("Integrity", "events with no deal", orphan_events, "= 0", orphan_events == 0)
        check("Integrity", "deals with missing customer or store", orphan_deals,
              "= 0", orphan_deals == 0)
        check("Integrity", "deals with nulls in required fields", null_deals,
              "= 0", null_deals == 0)

        non_physical = sum(
            1 for _row, view, _ctx in items
            if stores[view.store_id][0] not in cfg.PHYSICAL_CATEGORIES
        )
        check("Integrity", "deals at non-physical stores", non_physical,
              "= 0", non_physical == 0)

        bad_order = sum(
            1 for _row, view, _ctx in items
            if sum(1 for e in view.events if e.type == E.ORDER_CREATED) != 1
        )
        check("Integrity", "deals without exactly one order_created", bad_order,
              "= 0", bad_order == 0)

        consistency_issues = 0
        for row, view, _ctx in items:
            consistency_issues += len(check_consistency(view, _utc(row.closed_at_utc)))
        check("Consistency", "lifecycle_deals vs event_log mismatches",
              consistency_issues, "= 0", consistency_issues == 0)

        # ---- Distributions ----
        n = len(items)
        n_cust = sum(cust_profiles.values())
        for name, target in {"healthy": 0.92, "default_prone": 0.065, "fraud_actor": 0.015}.items():
            share = cust_profiles[name] / n_cust
            check("Distribution", f"customer share: {name}", _pct(share),
                  f"{target:.1%} +/-1pp", abs(share - target) <= 0.01)

        n_store = sum(store_profiles.values())
        for name, target in {"legitimate": 0.88, "high_dispute": 0.08, "fraud": 0.04}.items():
            share = store_profiles[name] / n_store
            check("Distribution", f"store share: {name}", _pct(share),
                  f"{target:.1%} +/-2pp", abs(share - target) <= 0.02)

        scen = Counter(row.synthetic_scenario for row, _v, _c in items)
        happy_share = scen["happy_path"] / n
        check("Distribution", "happy-path share of deals", _pct(happy_share),
              "79% to 82%", 0.79 <= happy_share <= 0.82)
        fraud_share = sum(v for k, v in scen.items() if k.startswith("fraud_")) / n
        check("Distribution", "fraud share of deals", _pct(fraud_share),
              "0.5% to 1.5%", 0.005 <= fraud_share <= 0.015)

        # ---- Label and lateness rates ----
        happy_late, happy_n = _late_rate(items, "happy_path")
        check("Labels", f"happy-path late rate (n={happy_n})", _pct(happy_late),
              "3% to 12%", happy_late is not None and 0.03 <= happy_late <= 0.12)
        for scenario, floor in (("store_delay", 0.95),
                                ("delivery_delay", 0.95),
                                ("store_packing_delay", 0.40)):
            rate, nd = _late_rate(items, scenario)
            check("Labels", f"{scenario} late rate (n={nd})", _pct(rate),
                  f">= {floor:.0%}", rate is not None and rate >= floor)

        # ---- Business-day and business-hours rules ----
        dispatch_bad = 0
        store_bad = Counter()
        carrier_bad = Counter()
        for _row, view, _ctx in items:
            for e in view.events:
                if e.type == E.DISPATCHED:
                    local = to_riyadh(e.at)
                    if (local.weekday() not in STORE_SCHEDULE.dispatch_weekdays
                            or holiday_name(local.date()) is not None):
                        dispatch_bad += 1
                if e.actor == ActorType.STORE and not _inside_hours(e.at, STORE_SCHEDULE):
                    store_bad[e.type.value] += 1
                if e.actor == ActorType.CARRIER and not _inside_hours(e.at, CARRIER_SCHEDULE):
                    carrier_bad[e.type.value] += 1

        check("Business days", "dispatched on a closed or non-dispatch day",
              dispatch_bad, "= 0", dispatch_bad == 0)
        check("Business days", "store events outside store hours",
              sum(store_bad.values()), "= 0", sum(store_bad.values()) == 0)
        check("Business days", "carrier events outside carrier hours",
              sum(carrier_bad.values()), "= 0", sum(carrier_bad.values()) == 0)
        if store_bad:
            DETAILS.append("Store events outside hours, by type: "
                           + ", ".join(f"{k} {v}" for k, v in store_bad.most_common(5)))
        if carrier_bad:
            DETAILS.append("Carrier events outside hours, by type: "
                           + ", ".join(f"{k} {v}" for k, v in carrier_bad.most_common(5)))

        # ---- Derived table ----
        as_of = cfg.SIM_END_UTC
        lo = as_of - timedelta(days=WINDOW_DAYS)
        stores_in_window = {view.store_id for _r, view, _c in items
                            if lo <= view.created_at <= as_of}
        rows = s.query(StoreStats).count()
        check("Derived", "store_stats rows vs stores with deals in window",
              f"{rows} vs {len(stores_in_window)}", "equal",
              rows == len(stores_in_window))

        # ---- Early signal (roadmap section 7) ----
        result = evaluate([(view, ctx, row.synthetic_scenario) for row, view, ctx in items])
        for wtype, m in result.metrics.items():
            check("Early signal", f"{wtype.value}: caught before deadline",
                  f"{m.caught_early} of {m.problems}", ">= 1 caught",
                  m.caught_early >= 1)

    # ---- Output ----
    print(f"{'Group':<14}{'Check':<56}{'Value':>16}  {'Rule':<14}{'Result':>8}")
    for group, name, value, rule, ok in RESULTS:
        label = "PASS" if ok else "FAIL"
        print(f"{group:<14}{name:<56}{value:>16}  {rule:<14}{label:>8}")

    failed = [r for r in RESULTS if not r[4]]
    print()
    print(f"Checks: {len(RESULTS)}   passed: {len(RESULTS) - len(failed)}   failed: {len(failed)}")
    for line in DETAILS:
        print(line)
    print(f"Phase 1 validation: {'PASS' if not failed else 'FAIL'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()