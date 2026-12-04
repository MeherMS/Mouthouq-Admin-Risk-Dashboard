"""
Step 2: time-based split and two baselines for the checkpoint model.

Baselines:
  store_rate_only  - store_late_rate_90d used directly as the score
  logistic         - logistic regression on the same features

Evaluation is per stage, at a fixed review capacity (top share of rows
within each stage). Metrics are row-level; deal-level CIs come later.
"""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.lifecycle.checkpoints import STAGE_NAMES

TRAIN_START = pd.Timestamp("2026-02-01", tz="UTC")
TRAIN_END = pd.Timestamp("2026-06-01", tz="UTC")   # exclusive
TEST_START = pd.Timestamp("2026-08-01", tz="UTC")  # June and July are purged
REVIEW_SHARE = 0.02

NUMERIC = [
    "minutes_to_promise",
     "minutes_since_order",
    "store_late_rate_90d",
    "store_accept_median_min_90d",
    "customer_deals_prior_90d",
    "customer_cancels_90d",
]


def design(df: pd.DataFrame) -> pd.DataFrame:
    """Numeric features plus one-hot stage. order_created is the reference."""
    X = df[NUMERIC].astype(float).copy()
    for stage in (1, 2, 3):
        X[f"stage_{STAGE_NAMES[stage]}"] = (df["stage"] == stage).astype(float)
    return X


def split(df: pd.DataFrame):
    """Splits by deal creation time so all checkpoints of a deal stay together."""
    created = pd.to_datetime(df["deal_created_at"], utc=True)
    train = df[(created >= TRAIN_START) & (created < TRAIN_END)]
    test = df[created >= TEST_START]
    return train, test


def at_capacity(y: np.ndarray, score: np.ndarray, share: float):
    """Precision and recall when the top `share` of rows is reviewed."""
    n = max(1, int(round(len(y) * share)))
    flagged = np.argsort(-score, kind="stable")[:n]
    hits = int(y[flagged].sum())
    return hits / n, hits / int(y.sum())


def fit_logistic(train: pd.DataFrame):
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    model.fit(design(train), train["late"].to_numpy())
    return model


def fit_stage_models(train: pd.DataFrame):
    """One logistic model per stage, on that stage's rows only.
    Stage dummies are dropped because each model sees one stage."""
    models = {}
    for name in STAGE_NAMES.values():
        tr = train[train.stage_name == name]
        m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
        m.fit(tr[NUMERIC].astype(float), tr["late"].to_numpy())
        models[name] = m
    return models


def score_per_stage(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    models = fit_stage_models(train)
    out = np.zeros(len(test))
    for name, m in models.items():
        mask = (test["stage_name"] == name).to_numpy()
        out[mask] = m.predict_proba(test.loc[mask, NUMERIC].astype(float))[:, 1]
    return out


def score_all(train: pd.DataFrame, test: pd.DataFrame):
    model = fit_logistic(train)
    return {
        "store_rate_only": test["store_late_rate_90d"].to_numpy(),
        "logistic": model.predict_proba(design(test))[:, 1],
        "logistic_per_stage": score_per_stage(train, test),
    }

def evaluate(train: pd.DataFrame, test: pd.DataFrame, share: float = REVIEW_SHARE):
    """Returns one row per (model, group) with AUC, precision and recall."""
    y_all = test["late"].to_numpy()
    scores = score_all(train, test)

    groups = {"all": np.ones(len(test), dtype=bool)}
    for name in STAGE_NAMES.values():
        groups[name] = (test["stage_name"] == name).to_numpy()

    rows = []
    for model_name, s in scores.items():
        for gname, mask in groups.items():
            y = y_all[mask]
            if y.sum() == 0 or y.sum() == len(y):
                continue
            precision, recall = at_capacity(y, s[mask], share)
            rows.append({
                "model": model_name,
                "group": gname,
                "rows": int(mask.sum()),
                "late_rate": round(float(y.mean()), 3),
                "auc": round(float(roc_auc_score(y, s[mask])), 3),
                "precision_at_cap": round(precision, 3),
                "recall_at_cap": round(recall, 3),
            })
    return pd.DataFrame(rows), scores


def recall_by_scenario(test: pd.DataFrame, score: np.ndarray, share: float = REVIEW_SHARE):
    """Share of each scenario's late rows that fall in the overall top `share`.
    Reporting only: the scenario label is never a feature."""
    n = max(1, int(round(len(test) * share)))
    flagged = np.zeros(len(test), dtype=bool)
    flagged[np.argsort(-score, kind="stable")[:n]] = True
    late = test["late"].to_numpy().astype(bool)
    frame = pd.DataFrame({"scenario": test["scenario"].to_numpy(),
                          "late": late, "flagged": flagged})
    late_rows = frame[frame.late]
    return (
        late_rows.groupby("scenario")
        .agg(late_rows=("late", "size"), caught=("flagged", "sum"))
        .assign(recall=lambda t: (t.caught / t.late_rows).round(3))
        .sort_values("late_rows", ascending=False)
    )