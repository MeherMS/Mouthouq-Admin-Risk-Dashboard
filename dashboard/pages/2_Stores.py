import pandas as pd
import streamlit as st

import api_client
from api_client import ApiError
from common import (
    BAND_OPTIONS,
    STORE_ACTIONS,
    band_option_label,
    fmt_date,
    fmt_money,
    fmt_score,
    render_actions,
    render_history,
    render_note_form,
    render_score_history,
    render_sidebar,
    render_transaction_timeline,
    show_feedback,
    style_bands,
)
from i18n import t, t_optional
from theme import header, notice, score_card, section

st.set_page_config(page_title=t("page.stores"), layout="wide")
render_sidebar()

header(
    t("page.stores"),
    subtitle=t("stores.subtitle"),
    eyebrow=t("app.title"),
)

notice(t("stores.notice"))

# Values match AccountStatus in app/models.py. Labels are translated for display only.
ACCOUNT_STATUS_OPTIONS = ["Any", "active", "pending", "frozen", "rejected"]
# Values match the Store.category and Store.city values in the database.
CATEGORY_OPTIONS = ["Any", "automotive", "education", "electronics", "fashion", "furniture", "healthcare", "travel"]
CITY_OPTIONS = ["Any", "Dammam", "Jeddah", "Khobar", "Madinah", "Makkah", "Riyadh"]
# Keys are label keys, values are API sort fields.
SORT_OPTIONS = {
    "sort.store_id": "id",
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


def category_label(value: str | None) -> str:
    """Display text for a store category. Unknown values show as they are."""
    if value is None:
        return "—"
    return t_optional(f"category.{value}", value)


def category_option_label(value: str) -> str:
    if value == "Any":
        return t("common.any")
    return category_label(value)


def city_label(value: str | None) -> str:
    """Display text for a city. Unknown values show as they are."""
    if value is None:
        return "—"
    return t_optional(f"city.{value}", value)


def city_option_label(value: str) -> str:
    if value == "Any":
        return t("common.any")
    return city_label(value)


def order_label(value: str) -> str:
    return t(f"order.{value}")


def flatten_store(s: dict) -> dict:
    sc = s.get("scores") or {}
    return {
        t("col.id"): s["id"],
        t("col.name"): s["name"],
        t("col.category"): category_label(s["category"]),
        t("col.city"): city_label(s["city"]),
        t("col.reg_no"): s["commercial_registration_no"],
        t("col.status"): status_label(s["account_status"]),
        t("col.fraud_score"): sc.get("fraud_score"),
        t("col.fraud_band"): sc.get("fraud_band"),
        t("col.default_score"): sc.get("default_score"),
        t("col.default_band"): sc.get("default_band"),
        t("col.model"): sc.get("model_version") or "—",
        t("col.created"): fmt_date(s["created_at"]),
    }


def fmt_rate(value: float | None) -> str:
    """Format a fraction (0.15) as a percentage (15.0%)."""
    return "—" if value is None else f"{value * 100:.1f}%"


# ---------- Filters ----------

section(t("section.find_stores"))
c1, c2, c3, c4 = st.columns([3, 1.5, 1.5, 1.5])
q = c1.text_input(t("stores.search"))
status = c2.selectbox(
    t("filter.account_status"), ACCOUNT_STATUS_OPTIONS, format_func=status_option_label
)
fraud_band = c3.selectbox(
    t("col.fraud_band"), BAND_OPTIONS, format_func=band_option_label
)
default_band = c4.selectbox(
    t("col.default_band"), BAND_OPTIONS, format_func=band_option_label
)

c5, c6, c7, c8 = st.columns([2, 2, 2, 1])
category = c5.selectbox(t("filter.category"), CATEGORY_OPTIONS, format_func=category_option_label)
city = c6.selectbox(t("filter.city"), CITY_OPTIONS, format_func=city_option_label)
sort_key = c7.selectbox(t("filter.sort_by"), list(SORT_OPTIONS), format_func=t, index=0)
order = c8.selectbox(t("filter.order"), ORDER_OPTIONS, format_func=order_label, index=0)

# Reset to the first page whenever a filter or sort changes.
filters = (q, status, fraud_band, default_band, category, city, sort_key, order)
if st.session_state.get("store_filters") != filters:
    st.session_state["store_filters"] = filters
    st.session_state["store_offset"] = 0
offset = st.session_state.get("store_offset", 0)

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
if category != "Any":
    params["category"] = category
if city != "Any":
    params["city"] = city

# ---------- List ----------

try:
    page = api_client.get("/stores", params=params)
except ApiError as err:
    st.error(err.message)
    st.stop()

items = page["items"]
total = page["total"]

if items:
    table = style_bands(
        pd.DataFrame([flatten_store(s) for s in items]),
        [t("col.fraud_band"), t("col.default_band")],
    )
    event = st.dataframe(
        table,
        on_select="rerun",
        selection_mode="single-row",
        key="stores_table",
        hide_index=True,
        use_container_width=True,
    )
    selected_rows = event.selection.rows if event and event.selection else []
    if selected_rows:
        st.session_state["selected_store_id"] = items[selected_rows[0]]["id"]
else:
    st.info(t("stores.no_match"))

# Pagination
b1, b2, b3 = st.columns([1, 3, 1])
if b1.button(t("pager.previous"), key="store_prev", disabled=offset == 0):
    st.session_state["store_offset"] = max(0, offset - PAGE_SIZE)
    st.rerun()

if total:
    b2.caption(t(
        "pager.showing",
        start=offset + 1,
        end=offset + len(items),
        total=total,
    ))

if b3.button(t("pager.next"), key="store_next", disabled=offset + PAGE_SIZE >= total):
    st.session_state["store_offset"] = offset + PAGE_SIZE
    st.rerun()

# ---------- Profile ----------

st.divider()
selected_id = st.session_state.get("selected_store_id")
if selected_id is None:
    st.info(t("stores.select"))
    st.stop()

try:
    store = api_client.get(f"/stores/{selected_id}")
except ApiError as err:
    st.error(err.message)
    st.stop()

show_feedback()

st.markdown(f"### {store['name']}")
st.caption(t(
    "stores.profile_caption",
    id=store["id"],
    reg=store["commercial_registration_no"],
    category=category_label(store["category"]),
    city=city_label(store["city"]),
    status=status_label(store["account_status"]),
    date=fmt_date(store["created_at"]),
))

section(t("section.risk_scores"))
scores = store.get("scores")
if scores is None:
    notice(t("stores.unscored_profile"))
else:
    if scores["model_version"].startswith("placeholder"):
        notice(t("common.placeholder"))

    s1, s2 = st.columns(2)
    with s1:
        score_card(
            title=t("risk.fraud"),
            value=fmt_score(scores["fraud_score"]),
            band=scores["fraud_band"],
            note=t("score.fraud_note"),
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

    factors = scores.get("top_factors")
    if factors:
        section(t("section.why_score"))
        with st.expander(t("common.raw_data")):
            st.json(factors)

st.divider()
section(t("section.score_history"))
render_score_history("store", store["id"])

st.divider()
section(t("section.deal_stats"))
stats = store["stats"]
s1, s2, s3, s4, s5 = st.columns(5)
s1.metric(t("stats.total_deals"), f"{stats['total_deals']:,}")
s2.metric(t("stats.disputed"), f"{stats['disputed_deals']:,}")
s3.metric(t("stats.dispute_rate"), fmt_rate(stats["dispute_rate"]))
s4.metric(t("stats.refunded"), f"{stats['refunded_deals']:,}")
s5.metric(t("stats.refund_rate"), fmt_rate(stats["refund_rate"]))
st.caption(t("stores.stats_caption", count=f"{stats['paid_deals']:,}"))

st.divider()
section(t("section.recent_deals"))
deals = store.get("recent_deals", [])
if deals:
    st.dataframe(
        pd.DataFrame([
            {
                t("col.deal_id"): d["id"],
                t("col.customer_id"): d["customer_id"],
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
    st.caption(t("stores.no_deals"))

st.divider()
section(t("section.transactions"))
render_transaction_timeline(f"/stores/{store['id']}")

st.divider()
section(t("section.admin_actions"))
render_actions(f"/stores/{store['id']}", STORE_ACTIONS)
render_note_form(f"/stores/{store['id']}")

st.divider()
section(t("section.history"))
render_history(f"/stores/{store['id']}")