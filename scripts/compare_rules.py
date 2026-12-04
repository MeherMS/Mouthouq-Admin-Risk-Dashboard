"""
Compares the store-side rules with the per-stage logistic model at
handed_to_carrier, using the same test rows and the same number of flags.

A rule counts as flagging a checkpoint only if it fired at or before the
checkpoint time. The model is compared at the same flagged volume.

    python -m scripts.compare_rules
"""
import numpy as np

from app.db import SessionLocal
from app.lifecycle.baseline import score_per_stage, split
from app.lifecycle.checkpoints import build_checkpoints, load_inputs
from app.lifecycle.detector import detect
from app.lifecycle.loader import load_items
from app.lifecycle.models import WarningType as W

STORE_RULES = [W.STORE_NOT_ACCEPTING, W.PACKING_DELAY, W.DISPATCH_DELAY]
STAGE = "handed_to_carrier"


def precision_recall(y, flagged):
    n = int(flagged.sum())
    if n == 0:
        return 0, None, 0.0
    hits = int(y[flagged].sum())
    return n, hits / n, hits / int(y.sum())


def main():
    with SessionLocal() as session:
        deals, events, horizon = load_inputs(session)
        items = load_items(session)

    # Warnings each deal received, with the time each one fired.
    fires = {}
    for d, view, ctx in items:
        fires[d.id] = {w.warning_type: w.fire_at for w in detect(view, ctx)}

    df, _ = build_checkpoints(deals, events, horizon)
    train, test = split(df)
    scores = score_per_stage(train, test)

    mask = (test["stage_name"] == STAGE).to_numpy()
    t = test[mask]
    s = scores[mask]
    y = t["late"].to_numpy().astype(bool)

    # Rule flags at each checkpoint: fired at or before the checkpoint time.
    rule_flags = {}
    for wtype in STORE_RULES:
        rule_flags[wtype.value] = np.array([
            (wtype in fires.get(did, {})) and (fires[did][wtype] <= ts)
            for did, ts in zip(t["deal_id"], t["checkpoint_at"])
        ])
    rule_flags["any store rule"] = np.logical_or.reduce(list(rule_flags.values()))

    print(f"Test rows at {STAGE}: {len(t):,}   late rate: {y.mean():.3f}   late rows: {y.sum():,}\n")
    print(f"{'flag source':<24}{'flagged':>9}{'precision':>11}{'recall':>9}")
    for name, flagged in rule_flags.items():
        n, prec, rec = precision_recall(y, flagged)
        p = f"{prec:.3f}" if prec is not None else "n/a"
        print(f"{name:<24}{n:>9,}{p:>11}{rec:>9.3f}")

    # Model at the same volume as the union of store rules.
    n_rules = int(rule_flags["any store rule"].sum())
    if n_rules > 0:
        top = np.zeros(len(t), dtype=bool)
        top[np.argsort(-s, kind="stable")[:n_rules]] = True
        n, prec, rec = precision_recall(y, top)
        print(f"{'logistic, same volume':<24}{n:>9,}{prec:>11.3f}{rec:>9.3f}")

    # Model at the 2% review capacity used in the baseline.
    k = max(1, int(round(len(t) * 0.02)))
    top2 = np.zeros(len(t), dtype=bool)
    top2[np.argsort(-s, kind="stable")[:k]] = True
    n, prec, rec = precision_recall(y, top2)
    print(f"{'logistic, top 2%':<24}{n:>9,}{prec:>11.3f}{rec:>9.3f}")


if __name__ == "__main__":
    main()