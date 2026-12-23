import pandas as pd
import plotly.express as px
import streamlit as st

import api_client
from api_client import ApiError
from common import fmt_date, fmt_score, render_sidebar, style_bands
from i18n import t
from theme import COLORS, header, notice, section, style_figure

TOP_N = 10

BAND_CHART_COLORS = {
    "Low": COLORS["low"],
    "Medium": COLORS["medium"],
    "High": COLORS["high"],
    "Unscored": COLORS["unscored"],
}

st.set_page_config(page_title=t("page.overview"), layout="wide")
render_sidebar()

header(
    t("page.overview"),
    subtitle=t("overview.subtitle"),
    eyebrow=t("app.title"),
)

notice(t("overview.notice_stores"))

try:
    summary = api_client.get("/dashboard/summary")
except ApiError as err:
    st.error(err.message)
    st.stop()

model_version = summary.get("model_version")
if model_version is None:
    notice(t("overview.no_scores"))
else:
    if model_version.startswith("placeholder"):
        notice(t("common.placeholder"))
    st.caption(t("common.model_line", version=model_version, date=fmt_date(summary["computed_at"])))


def render_counts(block: dict) -> None:
    """KPI cards and band distribution chart for one entity type."""
    m1, m2, m3 = st.columns(3)
    m1.metric(t("kpi.total"), f"{block['total']:,}")
    m2.metric(t("kpi.high_fraud"), f"{block['fraud']['high']:,}")
    m3.metric(t("kpi.high_default"), f"{block['default']['high']:,}")

    section(t("overview.distribution"))
    rows = []
    for risk_key, risk_label in [("fraud", t("risk.fraud")), ("default", t("risk.default"))]:
        for band_key in ["low", "medium", "high", "unscored"]:
            rows.append({
                "Risk": risk_label,
                "Band": t(f"band.{band_key}"),
                "Count": block[risk_key][band_key],
            })

    band_order = [t(f"band.{k}") for k in ["low", "medium", "high", "unscored"]]
    color_map = {
        t("band.low"): COLORS["low"],
        t("band.medium"): COLORS["medium"],
        t("band.high"): COLORS["high"],
        t("band.unscored"): COLORS["unscored"],
    }

    fig = px.bar(
        pd.DataFrame(rows),
        x="Risk",
        y="Count",
        color="Band",
        barmode="group",
        color_discrete_map=color_map,
        category_orders={"Band": band_order},
        labels={"Count": t("chart.count")},
    )
    st.plotly_chart(style_figure(fig), use_container_width=True, config={"displayModeBar": False})


def render_top(entities: list[dict], risk: str) -> None:
    """Table of the riskiest entities for one risk type."""
    if not entities:
        st.info(t("overview.no_scored"))
        return
    score_label = t("col.fraud_score") if risk == "fraud" else t("col.default_percentile")
    type_key = "entity.customer"
    df = pd.DataFrame([
        {
            t("col.type"): t(f"entity.{e['entity_type']}"),
            t("col.id"): e["entity_id"],
            t("col.name"): e["name"],
            t("col.status"): t(f"status.{e['account_status']}", ) if f"status.{e['account_status']}" in _status_keys() else e["account_status"],
            score_label: fmt_score(e[f"{risk}_score"]),
            t("col.fraud_band") if risk == "fraud" else t("col.default_band"): e[f"{risk}_band"],
        }
        for e in entities
    ])
    band_col = t("col.fraud_band") if risk == "fraud" else t("col.default_band")
    st.dataframe(style_bands(df, [band_col]), use_container_width=True, hide_index=True)


def _status_keys() -> set:
    return {"status.active", "status.pending", "status.frozen", "status.rejected"}


tab_customers, tab_stores = st.tabs([t("entity.customer") + "s", t("entity.store") + "s"])
with tab_customers:
    render_counts(summary["customers"])
with tab_stores:
    render_counts(summary["stores"])

st.divider()
section(t("overview.top_fraud", n=TOP_N))
st.caption(t("overview.top_fraud_caption"))
render_top(summary["top_fraud"], "fraud")

st.divider()
section(t("overview.top_default", n=TOP_N))
st.caption(t("overview.top_default_caption"))
render_top(summary["top_default"], "default")