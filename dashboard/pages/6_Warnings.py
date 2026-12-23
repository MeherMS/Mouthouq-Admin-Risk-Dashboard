import pandas as pd
import streamlit as st

import api_client
from api_client import ApiError
from common import fmt_money, render_sidebar
from i18n import t, t_optional
from theme import header, notice, section

st.set_page_config(page_title=t("page.warnings"), layout="wide")
render_sidebar()

PAGE_SIZE = 50

# Warning type keys from detector.py. Labels and timing text are translated
# with warn.type.* and warn.timing.* keys.
WARNING_TYPES = [
    "store_not_accepting",
    "packing_delay",
    "dispatch_delay",
    "delivery_delay",
    "delivery_stuck",
    "rto_risk",
    "refund_anomaly",
    "cancellation_abuse",
    "fraud_signal",
]

# None means "Any". The problem filter sends "true" or "false" to the API.
TYPE_OPTIONS = [None] + WARNING_TYPES
PROBLEM_OPTIONS = [None, "true", "false"]


def _label(warning_type: str) -> str:
    return t_optional(f"warn.type.{warning_type}", warning_type)


def _timing(warning_type: str) -> str:
    return t_optional(f"warn.timing.{warning_type}", "")


def type_option_label(value) -> str:
    if value is None:
        return t("common.any")
    return _label(value)


def problem_option_label(value) -> str:
    if value is None:
        return t("common.any")
    if value == "true":
        return t("warn.option_problem")
    return t("warn.option_no_problem")


def _yes_no(value: bool) -> str:
    return t("common.yes") if value else t("common.no")


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def _hours(value: float | None) -> str:
    return "—" if value is None else f"{value:.1f}"


def _fmt_ts(value: str | None) -> str:
    if not value:
        return "—"
    return pd.to_datetime(value).strftime("%Y-%m-%d %H:%M")


header(
    t("page.warnings"),
    subtitle=t("warn.subtitle"),
    eyebrow=t("app.title"),
)

notice(t("warn.synthetic_notice"))

# ---------- Summary ----------

section(t("section.summary_by_type"))

try:
    summary_rows = api_client.get("/warnings/summary")
except ApiError as err:
    st.error(err.message)
    st.stop()

# outcome_label and actor_response come from the API in English.
summary_df = pd.DataFrame([
    {
        t("col.warning"): _label(r["warning_type"]),
        t("col.measured_against"): r["outcome_label"],
        t("col.fires"): r["fires"],
        t("col.problems_observed"): r["problem_observed"],
        t("col.precision"): _pct(r["precision"]),
        t("col.caught_early"): r["caught_early"],
        t("col.median_lead"): _hours(r["median_lead_hours"]),
        t("col.fires_when"): _timing(r["warning_type"]),
        t("col.actor_response"): r["actor_response"],
    }
    for r in summary_rows
])

st.dataframe(summary_df, hide_index=True, use_container_width=True)

st.caption(t("warn.summary_caption_1"))
st.caption(t("warn.summary_caption_2"))

# ---------- List ----------

section(t("section.warning_list"))

f1, f2 = st.columns(2)
type_key = f1.selectbox(
    t("warn.filter_type"), TYPE_OPTIONS, format_func=type_option_label
)
problem_key = f2.selectbox(
    t("warn.filter_problem"), PROBLEM_OPTIONS, format_func=problem_option_label
)

# Reset to the first page whenever a filter changes.
filters = (type_key, problem_key)
if st.session_state.get("warnings_filters") != filters:
    st.session_state["warnings_filters"] = filters
    st.session_state["warnings_offset"] = 0
offset = st.session_state.get("warnings_offset", 0)

params = {"limit": PAGE_SIZE, "offset": offset}
if type_key:
    params["warning_type"] = type_key
if problem_key:
    params["problem_observed"] = problem_key

try:
    page = api_client.get("/warnings", params=params)
except ApiError as err:
    st.error(err.message)
    st.stop()

items = page["items"]
total = page["total"]

if items:
    st.dataframe(
        pd.DataFrame([
            {
                t("col.id"): w["id"],
                t("col.issued"): _fmt_ts(w["issued_at_utc"]),
                t("col.warning"): _label(w["warning_type"]),
                t("col.deal_id"): w["deal_id"],
                t("col.problem_observed"): _yes_no(w["problem_observed"]),
                t("col.problem_at"): _fmt_ts(w["problem_at_utc"]),
                t("col.lead_h"): _hours(w["lead_hours"]),
                t("col.reason"): w["reason"],
            }
            for w in items
        ]),
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info(t("warn.none"))

b1, b2, b3 = st.columns([1, 3, 1])
if b1.button(t("pager.previous"), key="warn_prev", disabled=offset == 0):
    st.session_state["warnings_offset"] = max(0, offset - PAGE_SIZE)
    st.rerun()

if total:
    b2.caption(t(
        "pager.showing",
        start=offset + 1,
        end=offset + len(items),
        total=f"{total:,}",
    ))
else:
    b2.caption(t("pager.no_results"))

if b3.button(t("pager.next"), key="warn_next", disabled=offset + PAGE_SIZE >= total):
    st.session_state["warnings_offset"] = offset + PAGE_SIZE
    st.rerun()

# ---------- Detail ----------

section(t("section.warning_detail"))

if not items:
    st.caption(t("warn.select_filter"))
    st.stop()

options = {
    t(
        "warn.option_label",
        id=w["id"],
        label=_label(w["warning_type"]),
        deal=w["deal_id"],
    ): w["id"]
    for w in items
}
chosen = st.selectbox(t("warn.choose"), list(options))
warning_id = options[chosen]

try:
    w = api_client.get(f"/warnings/{warning_id}")
except ApiError as err:
    st.error(err.message)
    st.stop()

c1, c2, c3 = st.columns(3)
c1.metric(t("col.warning"), _label(w["warning_type"]))
c2.metric(t("col.problem_observed"), _yes_no(w["problem_observed"]))
c3.metric(t("col.lead_h"), _hours(w["lead_hours"]))

st.markdown(f"**{t('detail.fires')}:** {_timing(w['warning_type'])}")
st.markdown(f"**{t('detail.measured_against')}:** {w['outcome_label']}")
st.markdown(f"**{t('detail.reason')}:** {w['reason']}")
st.markdown(f"**{t('detail.problem_time')}:** {_fmt_ts(w['problem_at_utc'])}")
st.markdown(f"**{t('detail.actor_response')}:** {w['actor_response']}")
st.markdown(f"**{t('detail.recipient')}:** {w['recipient']}")

deal = w["deal"]
st.markdown(f"**{t('detail.deal')}**")
d1, d2, d3, d4 = st.columns(4)
d1.metric(t("col.deal_id"), f"{deal['id']:,}")
d2.metric(t("col.amount"), fmt_money(deal["amount_sar"]))
d3.metric(t("col.customer_id"), f"{deal['customer_id']:,}")
d4.metric(t("col.store_id"), f"{deal['store_id']:,}")

st.caption(t(
    "warn.deal_caption",
    created=_fmt_ts(deal["created_at_utc"]),
    promised=_fmt_ts(deal["promised_delivery_at_utc"]),
    closed=_fmt_ts(deal["closed_at_utc"]),
))