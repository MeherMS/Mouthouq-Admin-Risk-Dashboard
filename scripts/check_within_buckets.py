"""
Within handed_to_carrier: where do the top-2% flags fall, and does the
per-stage model rank deals inside each transit-time bucket?

    python -m scripts.check_within_buckets
"""
import pandas as pd
from sklearn.metrics import roc_auc_score

from app.db import SessionLocal
from app.lifecycle.baseline import REVIEW_SHARE, score_per_stage, split
from app.lifecycle.checkpoints import build_checkpoints, load_inputs

BUCKETS = [-1e9, 0, 60, 240, 720, 1440, 2880, 1e9]
LABELS = ["<0", "0-1h", "1-4h", "4-12h", "12-24h", "24-48h", "48h+"]


def main():
    with SessionLocal() as session:
        deals, events, horizon = load_inputs(session)
    df, _ = build_checkpoints(deals, events, horizon)
    train, test = split(df)

    test = test.copy()
    test["score"] = score_per_stage(train, test)
    t = test[test.stage_name == "handed_to_carrier"].copy()
    t["bucket"] = pd.cut(t.minutes_to_promise, bins=BUCKETS, labels=LABELS, right=False)

    k = max(1, int(round(len(t) * REVIEW_SHARE)))
    t["flag"] = False
    t.loc[t.score.nlargest(k).index, "flag"] = True

    rows = []
    for b in LABELS:
        g = t[t.bucket == b]
        if len(g) == 0:
            continue
        f = g[g.flag]
        auc = (roc_auc_score(g.late, g.score)
               if g.late.nunique() == 2 else float("nan"))
        rows.append({
            "bucket": b,
            "rows": len(g),
            "late_rate": round(g.late.mean(), 3),
            "flagged": len(f),
            "flag_hits": int(f.late.sum()),
            "flag_precision": round(f.late.mean(), 3) if len(f) else float("nan"),
            "auc_within": round(auc, 3),
        })

    print(f"Top {REVIEW_SHARE:.0%} flags: {k} rows\n")
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()