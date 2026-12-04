"""
Late rate at handed_to_carrier, by minutes left to promise at handover.
If the short buckets are near 100% late, the signal is transit-time arithmetic.

    python -m scripts.check_handover_buckets
"""
import pandas as pd

from app.db import SessionLocal
from app.lifecycle.baseline import split
from app.lifecycle.checkpoints import build_checkpoints, load_inputs

BUCKETS = [-1e9, 0, 60, 240, 720, 1440, 2880, 1e9]
LABELS = ["<0", "0-1h", "1-4h", "4-12h", "12-24h", "24-48h", "48h+"]


def main():
    with SessionLocal() as session:
        deals, events, horizon = load_inputs(session)
    df, _ = build_checkpoints(deals, events, horizon)
    _, test = split(df)
    t = test[test.stage_name == "handed_to_carrier"].copy()
    t["bucket"] = pd.cut(t.minutes_to_promise, bins=BUCKETS, labels=LABELS, right=False)
    out = (
        t.groupby("bucket", observed=False)
        .agg(rows=("late", "size"), late_rate=("late", "mean"))
        .round(3)
    )
    print(out.to_string())


if __name__ == "__main__":
    main()