"""
Stability check: single-feature AUC per stage, train period vs test period.
A sign flip between the two periods means the signal is not reliable.

    python -m scripts.check_stability
"""
from sklearn.metrics import roc_auc_score

from app.db import SessionLocal
from app.lifecycle.baseline import split
from app.lifecycle.checkpoints import build_checkpoints, load_inputs

STAGES = ["order_created", "store_accepted", "packed", "handed_to_carrier"]


def print_table(df, label):
    print(f"\n{label}")
    print(f"{'stage':<20}{'rows':>8}{'late_rate':>11}{'auc(-mtp)':>12}")
    for stage in STAGES:
        t = df[df.stage_name == stage]
        if t.late.nunique() < 2:
            print(f"{stage:<20}{len(t):>8,}  (only one class, skipped)")
            continue
        auc = roc_auc_score(t.late.to_numpy(), -t.minutes_to_promise.to_numpy())
        print(f"{stage:<20}{len(t):>8,}{t.late.mean():>11.3f}{auc:>12.3f}")


def main():
    with SessionLocal() as session:
        deals, events, horizon = load_inputs(session)
    df, _ = build_checkpoints(deals, events, horizon)
    train, test = split(df)
    print_table(train, "TRAIN period (deals created Feb to May 2026)")
    print_table(test, "TEST period (deals created from Aug 2026)")


if __name__ == "__main__":
    main()