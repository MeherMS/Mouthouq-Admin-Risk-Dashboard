"""
Builds the checkpoint dataset and prints a summary. Writes nothing.

Run from the project root:
    python -m scripts.build_checkpoints
"""
from app.db import SessionLocal  # confirm this name in app/db.py
from app.lifecycle.checkpoints import FEATURES, build_checkpoints, load_inputs


def _rate_table(df, by):
    return (
        df.groupby(by)
        .agg(rows=("late", "size"), late_rate=("late", "mean"))
        .round(3)
    )


def main():
    with SessionLocal() as session:
        deals, events, horizon = load_inputs(session)
    df, stats = build_checkpoints(deals, events, horizon)

    print("Stats:")
    for k, v in stats.items():
        print(f"  {k}: {v:,}")

    print(f"\nRows: {len(df):,}   Deals: {df.deal_id.nunique():,}")

    print("\nBy stage:")
    print(_rate_table(df, "stage_name"))

    print("\nBy scenario (reporting only, top 10 by rows):")
    print(_rate_table(df, "scenario").sort_values("rows", ascending=False).head(10))

    print("\nFeature summary:")
    print(df[FEATURES].describe().round(2).T)


if __name__ == "__main__":
    main()