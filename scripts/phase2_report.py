"""
Phase 2 report: rules detector lead time and precision (roadmap v2, Phase 2).

Read-only. Every row names its outcome. delivery_delay is reported under two
outcomes. Lead time is shown in calendar hours and in business hours, so the
clock question from the roadmap is answered with data.

Sanity check: the store_not_accepting and delivery_stuck rows must match
scripts.evaluate_detector (fires and precision).

PowerShell, from the project root:
    $env:DATABASE_URL = "sqlite:///./data/lifecycle_v9.db"
    python -m scripts.phase2_report
    Remove-Item Env:DATABASE_URL
"""
from statistics import median

from app.db import SessionLocal
from app.lifecycle.business_calendar import CARRIER_SCHEDULE, STORE_SCHEDULE, business_minutes_between
from app.lifecycle.detector import detect
from app.lifecycle.evaluation import OUTCOMES, _promise_missed
from app.lifecycle.loader import load_items
from app.lifecycle.models import WarningType as W

LOW_N = 30  # outcomes with fewer problems than this are marked low-confidence

# (row label, warning type, outcome function, clock schedule or None for calendar only)
ROWS = [
    ("store_not_accepting | store-caused late", W.STORE_NOT_ACCEPTING,
     OUTCOMES[W.STORE_NOT_ACCEPTING], STORE_SCHEDULE),
    ("packing_delay | store-caused late", W.PACKING_DELAY,
     OUTCOMES[W.PACKING_DELAY], STORE_SCHEDULE),
    ("dispatch_delay | store-caused late", W.DISPATCH_DELAY,
     OUTCOMES[W.DISPATCH_DELAY], STORE_SCHEDULE),
    ("delivery_delay | any late", W.DELIVERY_DELAY,
     _promise_missed, CARRIER_SCHEDULE),
    ("delivery_delay | carrier-caused late", W.DELIVERY_DELAY,
     OUTCOMES[W.DELIVERY_DELAY], CARRIER_SCHEDULE),
    ("delivery_stuck | never attempted", W.DELIVERY_STUCK,
     OUTCOMES[W.DELIVERY_STUCK], CARRIER_SCHEDULE),
    ("rto_risk | returned to store", W.RTO_RISK,
     OUTCOMES[W.RTO_RISK], None),
    ("refund_anomaly | proxy: RF-08 paid", W.REFUND_ANOMALY,
     OUTCOMES[W.REFUND_ANOMALY], None),
    ("cancellation_abuse | proxy: pre-dispatch cancel", W.CANCELLATION_ABUSE,
     OUTCOMES[W.CANCELLATION_ABUSE], None),
    ("fraud_signal | proxy: refund kept goods", W.FRAUD_SIGNAL,
     OUTCOMES[W.FRAUD_SIGNAL], None),
]


class _Row:
    def __init__(self):
        self.fires = 0
        self.on_problem = 0
        self.problems = 0
        self.caught = 0
        self.happy_fires = 0
        self.lead_cal = []
        self.lead_bus = []


def _pct(x):
    return "-" if x is None else f"{x:.1%}"


def _num(x):
    return "-" if x is None else f"{x:.1f}"


def main() -> None:
    stats = {label: _Row() for label, *_ in ROWS}
    n_happy = 0

    with SessionLocal() as s:
        items = load_items(s)

    for row, view, ctx in items:
        is_happy = row.synthetic_scenario == "happy_path"
        n_happy += is_happy
        fired = {w.warning_type: w for w in detect(view, ctx)}

        for label, wtype, outcome_fn, schedule in ROWS:
            r = stats[label]
            out = outcome_fn(view)
            if out.problem:
                r.problems += 1
            w = fired.get(wtype)
            if w is None:
                continue
            r.fires += 1
            if is_happy:
                r.happy_fires += 1
            if out.problem:
                r.on_problem += 1
                if w.fire_at < out.problem_at:
                    r.caught += 1
                    r.lead_cal.append((out.problem_at - w.fire_at).total_seconds() / 3600)
                    if schedule is not None:
                        r.lead_bus.append(
                            business_minutes_between(w.fire_at, out.problem_at, schedule) / 60
                        )

    print(f"Deals: {len(items)}    happy-path deals: {n_happy}")
    print()
    print(f"{'Row':<46}{'Fires':>7}{'Prec':>8}{'Problems':>10}{'Recall':>8}"
          f"{'Lead cal h':>12}{'Lead bus h':>12}{'Happy FP':>10}  Note")
    for label, *_ in ROWS:
        r = stats[label]
        precision = r.on_problem / r.fires if r.fires else None
        recall = r.caught / r.problems if r.problems else None
        note = "low n" if r.problems < LOW_N else ""
        print(f"{label:<46}{r.fires:>7}{_pct(precision):>8}{r.problems:>10}"
              f"{_pct(recall):>8}{_num(median(r.lead_cal) if r.lead_cal else None):>12}"
              f"{_num(median(r.lead_bus) if r.lead_bus else None):>12}"
              f"{_pct(r.happy_fires / n_happy if n_happy else None):>10}  {note}")

    print()
    print("Lead time is measured from the fire time to the problem time.")
    print("Calendar hours are shown for every row. Business hours use the store or carrier")
    print("schedule for that rule. A dash means the rule has no business clock.")


if __name__ == "__main__":
    main()