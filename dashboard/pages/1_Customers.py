import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import api_client
from api_client import ApiError
from common import (
    BAND_OPTIONS,
    CUSTOMER_ACTIONS,
    band_option_label,
    fmt_date,
    fmt_money,
    fmt_score,
    render_actions,
    render_history,
    render_note_form,
    render_score_history,
    render_shipment_stats,
    render_sidebar,
    render_transaction_timeline,
    show_feedback,
    style_bands,
)
from i18n import factor_label, t, t_optional
from theme import COLORS, header, notice, score_card, section, style_figure

st.set_page_config(page_title=t("page.customers"), layout="wide")
render_sidebar()

header(
    t("page.customers"),
    subtitle=t("customers.subtitle"),
    eyebrow=t("app.title"),
)

# Values match AccountStatus in app/models.py. Labels are translated for display only.
ACCOUNT_STATUS_OPTIONS = ["Any", "active", "pending", "frozen", "rejected"]
# Keys are label keys, values are API sort fields.
SORT_OPTIONS = {
    "sort.customer_id": "id",
    "sort.name": "name",
    "sort.created": "created_at",
    "sort.fraud_score": "fraud_score",
    "sort.default_score": "default_score",
}
ORDER_OPTIONS = ["asc", "desc"]
PAGE_SIZE = 50


def status_label(value: str | None) -> str:
    """Display text for an account status. Unknown values show as they are."""
    if value is None:
        return "—"
    return t_optional(f"status.{value}", value)


def status_option_label(value: str) -> str:
    """Display text for a status filter option. Use as format_func."""
    if value == "Any":
        return t("common.any")
    return status_label(value)


def order_label(value: str) -> str:
    return t(f"order.{value}")


def render_top_factors(raw) -> None:
    """Default drivers chart and fraud rules for one customer."""
    data = json.loads(raw) if isinstance(raw, str) else raw
    if not data or not isinstance(data, dict):
        st.caption(t("factors.none_yet"))
        return

    default_items = data.get("default", [])
    fraud_items = data.get("fraud", [])

    left, right = st.columns([3, 2])

    with left:
        st.markdown(f"**{t('factors.default_title')}**")
        if default_items:
            names = [factor_label(f["factor"]) for f in default_items][::-1]
            values = [f["log_odds_contribution"] for f in default_items][::-1]
            fig = go.Figure(go.Bar(
                x=values,
                y=names,
                orientation="h",
                marker_color=COLORS["high"],
            ))
            fig.update_layout(height=240, xaxis_title=t("factors.axis"))
            st.plotly_chart(
                style_figure(fig), use_container_width=True, config={"displayModeBar": False}
            )
        else:
            st.caption(t("factors.default_none"))

    with right:
        st.markdown(f"**{t('factors.fraud_title')}**")
        if fraud_items:
            for f in fraud_items:
                points = t("factors.points", points=f["points"])
                st.markdown(f"- {f['detail']} · **{points}**")
        else:
            st.caption(t("factors.fraud_none"))


def flatten_customer(c: dict) -> dict:
    s = c.get("scores") or {}
    return {
        t("col.id"): c["id"],
        t("col.name"): c["name"],
        t("col.phone"): c["phone"],
        t("col.email"): c["email"],
        t("col.status"): status_label(c["account_status"]),
        t("col.fraud_score"): s.get("fraud_score"),
        t("col.fraud_band"): s.get("fraud_band"),
        t("col.default_score"): s.get("default_score"),
        t("col.default_band"): s.get("default_band"),
        t("col.model"): s.get("model_version") or "—",
        t("col.created"): fmt_date(c["created_at"]),
    }


# ---------- Filters ----------

section(t("section.find_customers"))
c1, c2, c3, c4 = st.columns([3, 1.5, 1.5, 1.5])
q = c1.text_input(t("customers.search"))
status = c2.selectbox(
    t("filter.account_status"), ACCOUNT_STATUS_OPTIONS, format_func=status_option_label
)
fraud_band = c3.selectbox(
    t("col.fraud_band"), BAND_OPTIONS, format_func=band_option_label
)
default_band = c4.selectbox(
    t("col.default_band"), BAND_OPTIONS, format_func=band_option_label
)

c5, c6 = st.columns([2, 1])
sort_key = c5.selectbox(t("filter.sort_by"), list(SORT_OPTIONS), format_func=t, index=0)
order = c6.selectbox(t("filter.order"), ORDER_OPTIONS, format_func=order_label, index=0)

# Reset to the first page whenever a filter or sort changes.
filters = (q, status, fraud_band, default_band, sort_key, order)
if st.session_state.get("cust_filters") != filters:
    st.session_state["cust_filters"] = filters
    st.session_state["cust_offset"] = 0
offset = st.session_state.get("cust_offset", 0)

params = {
    "sort_by": SORT_OPTIONS[sort_key],
    "order": order,
    "limit": PAGE_SIZE,
    "offset": offset,
}
if q.strip():
    params["q"] = q.strip()
if status != "Any":
    params["account_status"] = status
if fraud_band != "Any":
    params["fraud_band"] = fraud_band
if default_band != "Any":
    params["default_band"] = default_band

# ---------- List ----------

try:
    page = api_client.get("/customers", params=params)
except ApiError as err:
    st.error(err.message)
    st.stop()

items = page["items"]
total = page["total"]

if items:
    table = style_bands(
        pd.DataFrame([flatten_customer(c) for c in items]),
        [t("col.fraud_band"), t("col.default_band")],
    )
    event = st.dataframe(
        table,
        on_select="rerun",
        selection_mode="single-row",
        key="customers_table",
        hide_index=True,
        use_container_width=True,
    )
    selected_rows = event.selection.rows if event and event.selection else []
    if selected_rows:
        st.session_state["selected_customer_id"] = items[selected_rows[0]]["id"]
else:
    st.info(t("customers.no_match"))

# Pagination
b1, b2, b3 = st.columns([1, 3, 1])
if b1.button(t("pager.previous"), key="cust_prev", disabled=offset == 0):
    st.session_state["cust_offset"] = max(0, offset - PAGE_SIZE)
    st.rerun()

if total:
    b2.caption(t(
        "pager.showing",
        start=offset + 1,
        end=offset + len(items),
        total=total,
    ))

if b3.button(t("pager.next"), key="cust_next", disabled=offset + PAGE_SIZE >= total):
    st.session_state["cust_offset"] = offset + PAGE_SIZE
    st.rerun()

# ---------- Profile ----------

st.divider()
selected_id = st.session_state.get("selected_customer_id")
if selected_id is None:
    st.info(t("customers.select"))
    st.stop()

try:
    cust = api_client.get(f"/customers/{selected_id}")
except ApiError as err:
    st.error(err.message)
    st.stop()

show_feedback()

st.markdown(f"### {cust['name']}")
st.caption(t(
    "customers.profile_caption",
    id=cust["id"],
    phone=cust["phone"],
    email=cust["email"],
    status=status_label(cust["account_status"]),
    date=fmt_date(cust["created_at"]),
))

section(t("section.risk_scores"))
scores = cust.get("scores")
if scores is None:
    notice(t("customers.no_score"))
else:
    if scores["model_version"].startswith("placeholder"):
        notice(t("common.placeholder"))

    s1, s2 = st.columns(2)
    with s1:
        score_card(
            title=t("risk.fraud"),
            value=fmt_score(scores["fraud_score"]),
            band=scores["fraud_band"],
            note=f"{t('score.fraud_note')} {t('score.fraud_rules_customer')}",
        )
    with s2:
        score_card(
            title=t("risk.default"),
            value=fmt_score(scores["default_score"]),
            band=scores["default_band"],
            note=t("score.default_note"),
        )

    st.caption(t(
        "common.model_line",
        version=scores["model_version"],
        date=fmt_date(scores["computed_at"]),
    ))

    section(t("section.why_score"))
    factors = scores.get("top_factors")
    render_top_factors(factors)
    if factors:
        with st.expander(t("common.raw_data")):
            st.json(factors)

st.divider()
section(t("section.score_history"))
render_score_history("customer", cust["id"])

st.divider()
section(t("section.shipments"))
render_shipment_stats(cust["id"])

st.divider()
section(t("section.recent_deals"))
deals = cust.get("recent_deals", [])
if deals:
    st.dataframe(
        pd.DataFrame([
            {
                t("col.deal_id"): d["id"],
                t("col.store"): d["store_name"],
                t("col.amount"): fmt_money(d["amount_sar"]),
                t("col.status"): d["status"],
                t("col.created"): fmt_date(d["created_at"]),
                t("col.closed"): fmt_date(d["closed_at"]),
            }
            for d in deals
        ]),
        hide_index=True,
        use_container_width=True,
    )
else:
    st.caption(t("customers.no_deals"))

st.divider()
section(t("section.transactions"))
render_transaction_timeline(f"/customers/{cust['id']}")

st.divider()
section(t("section.admin_actions"))
render_actions(f"/customers/{cust['id']}", CUSTOMER_ACTIONS)
render_note_form(f"/customers/{cust['id']}")

st.divider()
section(t("section.history"))
render_history(f"/customers/{cust['id']}")