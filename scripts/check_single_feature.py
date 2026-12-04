"""
Single-feature check: score rows by -minutes_to_promise, no model.
If this matches the logistic model at handed_to_carrier, the model adds nothing.

    python -m scripts.check_single_feature
"""
from sklearn.metrics import roc_auc_score

from app.db import SessionLocal
from app.lifecycle.baseline import REVIEW_SHARE, at_capacity, split
from app.lifecycle.checkpoints import build_checkpoints, load_inputs


def main():
    with SessionLocal() as session:
        deals, events, horizon = load_inputs(session)
    df, _ = build_checkpoints(deals, events, horizon)
    _, test = split(df)

    print(f"{'stage':<20}{'rows':>8}{'late_rate':>11}{'auc':>8}{'prec@2%':>10}{'recall@2%':>11}")
    for stage in ["order_created", "store_accepted", "packed", "handed_to_carrier"]:
        t = test[test.stage_name == stage]
        y = t.late.to_numpy()
        score = -t.minutes_to_promise.to_numpy()  # less time left = higher risk
        auc = roc_auc_score(y, score)
        precision, recall = at_capacity(y, score, REVIEW_SHARE)
        print(f"{stage:<20}{len(t):>8,}{y.mean():>11.3f}{auc:>8.3f}"
              f"{precision:>10.3f}{recall:>11.3f}")


if __name__ == "__main__":
    main()