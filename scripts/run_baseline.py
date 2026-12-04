"""
Runs the Step 2 baselines and prints the results. Writes nothing.

    python -m scripts.run_baseline
"""
from app.db import SessionLocal
from app.lifecycle.baseline import evaluate, recall_by_scenario, score_all, split
from app.lifecycle.checkpoints import build_checkpoints, load_inputs


def main():
    with SessionLocal() as session:
        deals, events, horizon = load_inputs(session)
    df, _ = build_checkpoints(deals, events, horizon)

    train, test = split(df)
    print(f"Train rows: {len(train):,}  deals: {train.deal_id.nunique():,}  "
          f"late rate: {train.late.mean():.3f}")
    print(f"Test rows:  {len(test):,}  deals: {test.deal_id.nunique():,}  "
          f"late rate: {test.late.mean():.3f}")

    results, scores = evaluate(train, test)
    print("\nResults at 2% review capacity (within each group):")
    print(results.to_string(index=False))

    print("\nLogistic: recall by scenario in the overall top 2% (reporting only):")
    print(recall_by_scenario(test, scores["logistic"]).to_string())


if __name__ == "__main__":
    main()