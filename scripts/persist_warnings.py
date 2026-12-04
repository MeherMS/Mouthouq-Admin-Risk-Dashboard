"""
Persist detected warnings and observed outcomes (Step 5b).

Detection uses only information available at each fire time. Outcomes are
judged afterwards from the full event history.

actor_acted is NULL for every warning: the actor response is not measured.
Any later event by the actor counts as a response, and carriers and stores
emit events constantly, so the flag would be meaningless.

Recipients and responsible actors are PROPOSED. Phase 0 does not define them.

Requires an empty warning table. Use a new database file, or clear it first.

PowerShell, from the project root:
    $env:DATABASE_URL = "sqlite:///./data/lifecycle_v6.db"
    python -m scripts.persist_warnings
    Remove-Item Env:DATABASE_URL
"""
from collections import Counter

from app.db import SessionLocal
from app.lifecycle.detector import detect
from app.lifecycle.evaluation import OUTCOMES
from app.lifecycle.loader import load_items
from app.lifecycle.models import DealWarning, WarningOutcome, WarningType as W

# PROPOSED recipients.
RECIPIENT = {
    W.STORE_NOT_ACCEPTING: "store",
    W.PACKING_DELAY: "store",
    W.DISPATCH_DELAY: "store",
    W.DELIVERY_DELAY: "customer",
    W.DELIVERY_STUCK: "carrier",
    W.RTO_RISK: "store",
    W.REFUND_ANOMALY: "admin",
    W.CANCELLATION_ABUSE: "admin",
    W.FRAUD_SIGNAL: "admin",
}

# Section 6 "Fire at" values in minutes. 0 means fire at the triggering event.
TARGET_LEAD_MIN = {
    W.STORE_NOT_ACCEPTING: 120,
    W.PACKING_DELAY: 180,
    W.DISPATCH_DELAY: 120,
    W.DELIVERY_DELAY: 1440,
    W.DELIVERY_STUCK: 720,
    W.RTO_RISK: 0,
    W.REFUND_ANOMALY: 0,
    W.CANCELLATION_ABUSE: 0,
    W.FRAUD_SIGNAL: 0,
}


def main() -> None:
    with SessionLocal() as s:
        if s.query(DealWarning.id).first() is not None:
            raise SystemExit(
                "warning table already has rows. Use a new database file, "
                "or clear it with:\n"
                "  DELETE FROM warning_outcome;\n  DELETE FROM warning;"
            )

        written = Counter()
        n = 0
        for _row, view, ctx in load_items(s):
            for w in detect(view, ctx):
                warning = DealWarning(
                    deal_id=view.deal_id,
                    warning_type=w.warning_type,
                    recipient=RECIPIENT[w.warning_type],
                    issued_at_utc=w.fire_at,
                    reason=w.reason,
                    target_lead_minutes=TARGET_LEAD_MIN[w.warning_type],
                )
                s.add(warning)
                s.flush()

                out = OUTCOMES[w.warning_type](view)
                s.add(WarningOutcome(
                    warning_id=warning.id,
                    problem_occurred=out.problem,
                    problem_occurred_at_utc=out.problem_at,
                    actor_acted=None,  # not measured
                    actor_acted_at_utc=None,
                ))
                written[w.warning_type.value] += 1
                n += 1
                if n % 2000 == 0:
                    s.commit()
        s.commit()

    print(f"Warnings written: {n}")
    for name, count in sorted(written.items(), key=lambda kv: -kv[1]):
        print(f"  {name:<22}{count:>8}")


if __name__ == "__main__":
    main()