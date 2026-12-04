"""
Generate lifecycle deals with scenarios (Steps 4a to 4d).

event_log is append-only, so the script refuses to run on a database that
already has lifecycle deals. Use a new database file.

PowerShell, from the project root:
    $env:DATABASE_URL = "sqlite:///./data/lifecycle_v4.db"
    alembic upgrade head
    python -m scripts.generate_population --full --reset
    python -m scripts.generate_lifecycle --deals 20000
    Remove-Item Env:DATABASE_URL
"""
import argparse
from collections import Counter
from datetime import timedelta, timezone

import numpy as np

from app.db import SessionLocal
from app.lifecycle import generator_config as cfg
from app.lifecycle.events import EventType
from app.lifecycle.generator import (
    build_physical_deal,
    is_late,
    sample_amount,
    sample_created_at,
    sample_new_account_created,
)
from app.lifecycle.models import ActorType, EventLog, LifecycleDeal
from app.models import Customer, Store

SCENARIO_NAMES = tuple(cfg.SCENARIO_WEIGHTS)
_weights = np.array([cfg.SCENARIO_WEIGHTS[s] for s in SCENARIO_NAMES], dtype=float)
SCENARIO_PROBS = _weights / _weights.sum()
FRAUD_SCENARIOS = frozenset(s for s in SCENARIO_NAMES if s.startswith("fraud_"))
FRAUD_STORE_SCENARIOS = frozenset({"fraud_store_collusion"})


def _utc(dt):
    """SQLite returns naive datetimes. The v1 code stored UTC, so treat naive as UTC."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _write_deal(session, spec, customer_id, store_id) -> None:
    deal = LifecycleDeal(
        customer_id=customer_id,
        store_id=store_id,
        amount_sar=spec.amount_sar,
        created_at_utc=spec.created_at_utc,
        promised_delivery_at_utc=spec.promised_delivery_at_utc,
        grace_period_hours=spec.grace_period_hours,
        cancel_fee_before_dispatch_pct=spec.cancel_fee_before_dispatch_pct,
        cancel_fee_after_dispatch_pct=spec.cancel_fee_after_dispatch_pct,
        closed_at_utc=spec.closed_at_utc,
        synthetic_scenario=spec.synthetic_scenario,
    )
    session.add(deal)
    session.flush()  # get deal.id
    for e in spec.events:
        session.add(
            EventLog(
                deal_id=deal.id,
                event_type=e.event_type,
                actor=e.actor,
                source=e.source,
                occurred_at_utc=e.occurred_at_utc,
                payload=e.payload,
            )
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--deals", type=int, default=20000)
    args = parser.parse_args()

    rng = np.random.default_rng(cfg.SEED)
    window_end = cfg.SIM_END_UTC - timedelta(days=cfg.DEAL_TAIL_DAYS)
    window_start = cfg.SIM_END_UTC - timedelta(days=cfg.SIM_DAYS)

    with SessionLocal() as session:
        if session.query(LifecycleDeal.id).first() is not None:
            raise SystemExit(
                "lifecycle_deals already has rows. event_log cannot be cleared "
                "(append-only). Use a new database file."
            )

        customers = [
            (c.id, c.city, _utc(c.created_at))
            for c in session.query(Customer).all()
        ]
        fraud_customers = [
            (c.id, c.city, _utc(c.created_at))
            for c in session.query(Customer)
            .filter(Customer.synthetic_profile == "fraud_actor")
            .all()
        ]
        physical = (
            session.query(Store)
            .filter(Store.category.in_(sorted(cfg.PHYSICAL_CATEGORIES)))
            .all()
        )
        normal_stores = [(s.id, s.city) for s in physical if s.synthetic_profile != "fraud"]
        fraud_stores = [(s.id, s.city) for s in physical if s.synthetic_profile == "fraud"]

        if not customers or not normal_stores:
            raise SystemExit("No customers or no physical-category stores found.")
        if not fraud_customers:
            raise SystemExit("No fraud_actor customers found. Run generate_population first.")
        if not fraud_stores:
            raise SystemExit(
                "No fraud stores found. Run the population script with the store "
                "profile change, then regenerate."
            )

        made = skipped = event_count = since_commit = 0
        scenario_count = Counter()
        scenario_delivered = Counter()
        scenario_late = Counter()

        attempts = 0
        max_attempts = args.deals * 5
        while made < args.deals and attempts < max_attempts:
            attempts += 1
            scenario = SCENARIO_NAMES[int(rng.choice(len(SCENARIO_NAMES), p=SCENARIO_PROBS))]

            pool = fraud_customers if scenario in FRAUD_SCENARIOS else customers
            customer_id, customer_city, customer_created = pool[int(rng.integers(len(pool)))]

            store_pool = fraud_stores if scenario in FRAUD_STORE_SCENARIOS else normal_stores
            store_id, store_city = store_pool[int(rng.integers(len(store_pool)))]

            if scenario == "fraud_high_value_new":
                created = sample_new_account_created(rng, customer_created, window_start, window_end)
                amount_median = cfg.HIGH_VALUE_MEDIAN_SAR
            else:
                created = sample_created_at(rng, customer_created, window_start, window_end)
                amount_median = None
            if created is None:
                skipped += 1
                continue

            if scenario == "fraud_cancel_burst":
                starts = [
                    created + timedelta(hours=float(rng.uniform(0, cfg.BURST_WINDOW_HOURS)))
                    for _ in range(cfg.BURST_SIZE)
                ]
            else:
                starts = [created]

            for start in starts:
                if start > window_end:
                    skipped += 1
                    continue

                spec = build_physical_deal(
                    rng,
                    customer_id=customer_id,
                    store_id=store_id,
                    store_city=store_city,
                    customer_city=customer_city,
                    created_at_utc=start,
                    amount_sar=sample_amount(rng, median=amount_median),
                    scenario=scenario,
                )
                _write_deal(session, spec, customer_id, store_id)

                made += 1
                since_commit += 1
                event_count += len(spec.events)
                scenario_count[scenario] += 1
                if any(e.event_type == EventType.DELIVERED and e.actor == ActorType.CARRIER
                       for e in spec.events):
                    scenario_delivered[scenario] += 1
                    if is_late(spec):
                        scenario_late[scenario] += 1

            if since_commit >= 1000:
                session.commit()
                since_commit = 0

        session.commit()

    if made < args.deals:
        print(f"WARNING: stopped at {made} deals after {attempts} attempts (target {args.deals}).")

    print(f"Deals created:                 {made}")
    print(f"Skipped (outside window):      {skipped}")
    print(f"Events written:                {event_count}")
    print()
    print(f"{'Scenario':<26}{'Deals':>8}{'Delivered':>12}{'Late':>8}{'Late %':>9}")
    for name in SCENARIO_NAMES:
        n = scenario_count[name]
        d = scenario_delivered[name]
        late = scenario_late[name]
        pct = f"{late / d:.1%}" if d else "-"
        print(f"{name:<26}{n:>8}{d:>12}{late:>8}{pct:>9}")


if __name__ == "__main__":
    main()