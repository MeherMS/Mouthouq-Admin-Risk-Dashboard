"""
Within handed_to_carrier, 24-48h and 48h+ buckets:
1. Single-feature AUC, including the promise window (promise minus order time).
   If promise_window alone matches the model, the model is learning the promise formula.
2. Late rate and top-2% flags by scenario, to see which injected patterns drive the signal.

    python -m scripts.check_promise_window
"""
import pandas as pd
from sklearn.metrics import roc_auc_score

from app.db import SessionLocal
from app.lifecycle.baseline import REVIEW_SHARE, score_per_stage, split
from app.lifecycle.checkpoints import build_checkpoints, load_inputs

BUCKETS = [-1e9, 0, 60, 240, 720, 1440, 2880, 1e9]
LABELS = ["<0", "0-1h", "1-4h", "4-12h", "12-24h", "24-48h", "48h+"]
FEATURES = [
    "minutes_to_promise",
    "promise_window_min",
    "store_late_rate_90d",
    "store_accept_median_min_90d",
    "customer_deals_prior_90d",
    "customer_cancels_90d",
]


def main():
    with SessionLocal() as session:
        deals, events, horizon = load_inputs(session)
    df, _ = build_checkpoints(deals, events, horizon)
    train, test = split(df)

    t = test[test.stage_name == "handed_to_carrier"].copy()
    t["score"] = score_per_stage(train, test)[(test.stage_name == "handed_to_carrier").to_numpy()]
    created = pd.to_datetime(t["deal_created_at"], utc=True)
    checked = pd.to_datetime(t["checkpoint_at"], utc=True)
    t["promise_window_min"] = t["minutes_to_promise"] + (checked - created).dt.total_seconds() / 60
    t["bucket"] = pd.cut(t.minutes_to_promise, bins=BUCKETS, labels=LABELS, right=False)

    k = max(1, int(round(len(t) * REVIEW_SHARE)))
    t["flag"] = False
    t.loc[t.score.nlargest(k).index, "flag"] = True

    for b in ["24-48h", "48h+"]:
        g = t[t.bucket == b]
        print(f"\n=== Bucket {b}: {len(g):,} rows, late rate {g.late.mean():.3f} ===")
        print("Single-feature AUC (0.5 = no signal; below 0.5 = reversed):")
        for f in FEATURES:
            if g.late.nunique() == 2:
                print(f"  {f:<30}{roc_auc_score(g.late, g[f]):>8.3f}")
        print(f"  {'model score':<30}{roc_auc_score(g.late, g.score):>8.3f}")

        sc = (
            g.groupby("scenario")
            .agg(rows=("late", "size"), late_rate=("late", "mean"),
                 flagged=("flag", "sum"),
                 flag_hits=("late", lambda s: int(s[g.loc[s.index, "flag"]].sum())))
            .sort_values("rows", ascending=False)
            .round(3)
        )
        print("\nBy scenario (reporting only):")
        print(sc.head(12).to_string())


if __name__ == "__main__":
    main()