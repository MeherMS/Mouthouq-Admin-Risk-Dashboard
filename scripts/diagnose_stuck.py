"""
Diagnostic: gaps between consecutive carrier events on happy-path deals.
Shows which pair of events produces the delivery_stuck false positives.
Read-only.

PowerShell, from the project root:
    $env:DATABASE_URL = "sqlite:///./data/lifecycle_v4.db"
    python -m scripts.diagnose_stuck
    Remove-Item Env:DATABASE_URL
"""
from collections import defaultdict
from statistics import median

from app.db import SessionLocal
from app.lifecycle.business_calendar import CARRIER_SCHEDULE, business_minutes_between
from app.lifecycle.detector import CARRIER_MOVES, DELIVERY_STUCK_MIN
from app.lifecycle.loader import load_items
from app.lifecycle.models import ActorType


def main() -> None:
    gaps = defaultdict(list)
    with SessionLocal() as s:
        for row, view, _ctx in load_items(s):
            if row.synthetic_scenario != "happy_path":
                continue
            moves = [e for e in view.events
                     if e.type in CARRIER_MOVES and e.actor == ActorType.CARRIER]
            for a, b in zip(moves, moves[1:]):
                gaps[(a.type.value, b.type.value)].append(
                    business_minutes_between(a.at, b.at, CARRIER_SCHEDULE)
                )

    print(f"Rule threshold: {DELIVERY_STUCK_MIN} business minutes")
    print()
    print(f"{'From':<22}{'To':<22}{'Pairs':>8}{'Median':>9}{'Max':>9}{'Over':>8}")
    for (a, b), vals in sorted(gaps.items(), key=lambda kv: -max(kv[1])):
        over = sum(v > DELIVERY_STUCK_MIN for v in vals)
        print(f"{a:<22}{b:<22}{len(vals):>8}{median(vals):>9.0f}{max(vals):>9.0f}{over:>8}")


if __name__ == "__main__":
    main()