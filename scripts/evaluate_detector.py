"""
Run the rules detector over the lifecycle database and print metrics (Step 5).
Nothing is written to the database.

PowerShell, from the project root:
    $env:DATABASE_URL = "sqlite:///./data/lifecycle_v4.db"
    python -m scripts.evaluate_detector
    Remove-Item Env:DATABASE_URL
"""
from app.db import SessionLocal
from app.lifecycle.evaluation import evaluate
from app.lifecycle.loader import load_items


def _pct(x):
    return "-" if x is None else f"{x:.1%}"


def _num(x):
    return "-" if x is None else f"{x:.1f}"


def main() -> None:
    with SessionLocal() as s:
        items = [(view, ctx, row.synthetic_scenario) for row, view, ctx in load_items(s)]

    result = evaluate(items)

    print(f"Deals evaluated: {result.n_deals}    happy-path deals: {result.n_happy}")
    print()
    print(f"{'Warning':<22}{'Fires':>8}{'Precision':>11}{'Problems':>10}"
          f"{'Recall':>9}{'Median lead h':>15}{'Happy FP':>10}")
    for wtype, m in result.metrics.items():
        fp = m.happy_fires / result.n_happy if result.n_happy else None
        print(f"{wtype.value:<22}{m.fires:>8}{_pct(m.precision):>11}{m.problems:>10}"
              f"{_pct(m.recall):>9}{_num(m.median_lead):>15}{_pct(fp):>10}")


if __name__ == "__main__":
    main()