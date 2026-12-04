"""
Populate store_stats from the event log and check lifecycle_deals against its
events (Step 6). store_stats is rebuilt on every run. lifecycle_deals and
event_log are only read.

PowerShell, from the project root:
    $env:DATABASE_URL = "sqlite:///./data/lifecycle_v8.db"
    python -m scripts.build_store_stats
    Remove-Item Env:DATABASE_URL
"""
from collections import Counter
from datetime import timezone

from app.db import SessionLocal
from app.lifecycle import generator_config as cfg
from app.lifecycle.loader import load_items
from app.lifecycle.models import StoreStats
from app.lifecycle.store_stats import WINDOW_DAYS, check_consistency, compute_store_stats


def _utc(dt):
    """SQLite returns naive datetimes. The stored values are UTC."""
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def main() -> None:
    as_of = cfg.SIM_END_UTC

    with SessionLocal() as s:
        items = load_items(s)

        issue_counts: Counter = Counter()
        examples = []
        for row, view, _ctx in items:
            found = check_consistency(view, _utc(row.closed_at_utc))
            for issue in found:
                issue_counts[issue] += 1
            if found and len(examples) < 5:
                examples.append((view.deal_id, found))

        rows = compute_store_stats([view for _row, view, _ctx in items], as_of=as_of)

        s.query(StoreStats).delete()
        for r in rows:
            s.add(StoreStats(
                store_id=r.store_id,
                as_of_utc=r.as_of_utc,
                window_days=r.window_days,
                acceptance_minutes_median=r.acceptance_minutes_median,
                packing_minutes_median=r.packing_minutes_median,
                delay_rate=r.delay_rate,
                rto_rate=r.rto_rate,
                refund_rate=r.refund_rate,
                mismatch_count=r.mismatch_count,
            ))
        s.commit()

    deals_in_window = sum(r.deal_count for r in rows)
    print(f"store_stats rows written: {len(rows)} (window {WINDOW_DAYS} days, as of {as_of.date()})")
    print(f"deals counted in window:  {deals_in_window}")
    print()
    print("Consistency check (lifecycle_deals vs event_log)")
    print(f"  deals checked:          {len(items)}")
    if not issue_counts:
        print("  result:                 PASS, no mismatches")
    else:
        print(f"  result:                 FAIL, {sum(issue_counts.values())} issue(s)")
        for issue, count in issue_counts.most_common():
            print(f"    {issue:<50}{count:>8}")
        print("  first examples (deal_id, issues):")
        for deal_id, found in examples:
            print(f"    {deal_id}: {'; '.join(found)}")


if __name__ == "__main__":
    main()