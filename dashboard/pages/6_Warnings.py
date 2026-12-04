import pandas as pd
import streamlit as st

import api_client
from api_client import ApiError
from common import render_sidebar
from theme import header, notice, section, style_figure

st.set_page_config(page_title="Warnings", layout="wide")
render_sidebar()

PAGE_SIZE = 50

# Rule descriptions. The timing text comes from detector.py. It describes when the
# rule fires and does not say whether the rule is good or bad.
WARNING_INFO = {
    "store_not_accepting": {
        "label": "Store not accepting",
        "timing": "Fires 2 store hours after the order, if the store has not accepted.",
    },
    "packing_delay": {
        "label": "Packing delay",
        "timing": "Fires 3 store hours after acceptance, if packing has not started.",
    },
    "dispatch_delay": {
        "label": "Dispatch delay",
        "timing": "Fires 2 hours before the store's dispatch cutoff, if packed but not dispatched.",
    },
    "delivery_delay": {
        "label": "Delivery delay",
        "timing": "Fires when the carrier's ETA is later than the promised date.",
    },
    "delivery_stuck": {
        "label": "Delivery stuck",
        "timing": "Fires after 12 carrier business hours with no movement.",
    },
    "rto_risk": {
        "label": "Return risk",
        "timing": "Fires at the first refusal or address failure, or at the second failed attempt.",
    },
    "refund_anomaly": {
        "label": "Refund anomaly",
        "timing": "Fires at a refund request when the customer made an earlier refund request in 90 days.",
    },
    "cancellation_abuse": {
        "label": "Cancellation abuse",
        "timing": "Fires at a cancellation request when the customer cancelled earlier in 30 days.",
    },
    "fraud_signal": {
        "label": "Fraud signal",
        "timing": "Fires at order time when the phone number is shared with an earlier account.",
    },
}

TYPE_OPTIONS = {"Any": None}
TYPE_OPTIONS.update({info["label"]: key for key, info in WARNING_INFO.items()})

PROBLEM_OPTIONS = {
    "Any": None,
    "Problem observed": "true",
    "No problem observed": "false",
}


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def _hours(value: float | None) -> str:
    return "—" if value is None else f"{value:.1f}"


def _fmt_ts(value: str | None) -> str:
    if not value:
        return "—"
    return pd.to_datetime(value).strftime("%Y-%m-%d %H:%M")


def _label(warning_type: str) -> str:
    return WARNING_INFO.get(warning_type, {}).get("label", warning_type)


header(
    "Warnings",
    subtitle="Warnings issued by the rules detector, with the outcome observed afterwards. Read-only.",
    eyebrow="Admin Risk Dashboard",
)

notice(
    "<strong>Synthetic data.</strong> Every outcome comes from the simulator's rules. "
    "These results are pipeline tests, not evidence of performance on real deals."
)

# ---------- Summary ----------

section("Summary by warning type")

try:
    summary_rows = api_client.get("/warnings/summary")
except ApiError as err:
    st.error(err.message)
    st.stop()

summary_df = pd.DataFrame([
    {
        "Warning": _label(r["warning_type"]),
        "Measured against": r["outcome_label"],
        "Fires": r["fires"],
        "Problems observed": r["problem_observed"],
        "Precision": _pct(r["precision"]),
        "Caught early": r["caught_early"],
        "Median lead (h)": _hours(r["median_lead_hours"]),
        "Fires when": WARNING_INFO.get(r["warning_type"], {}).get("timing", ""),
        "Actor response": r["actor_response"],
    }
    for r in summary_rows
])

st.dataframe(summary_df, hide_index=True, use_container_width=True)

st.caption(
    "Precision is the share of fires whose outcome was a problem. Median lead is measured "
    "from the fire time to the problem time, for warnings that fired first."
)
st.caption(
    "Store rules fire at a fixed offset from a trigger, so their lead time mostly shows that "
    "offset. It is not evidence that the rule works. Proxy outcomes (refund, cancellation, "
    "fraud) are indicative only. Actor response is not measured for any warning."
)

# ---------- List ----------

section("Warning list")

f1, f2 = st.columns(2)
type_label = f1.selectbox("Warning type", list(TYPE_OPTIONS))
problem_label = f2.selectbox("Problem observed", list(PROBLEM_OPTIONS))

# Reset to the first page whenever a filter changes.
filters = (type_label, problem_label)
if st.session_state.get("warnings_filters") != filters:
    st.session_state["warnings_filters"] = filters
    st.session_state["warnings_offset"] = 0
offset = st.session_state.get("warnings_offset", 0)

params = {"limit": PAGE_SIZE, "offset": offset}
if TYPE_OPTIONS[type_label]:
    params["warning_type"] = TYPE_OPTIONS[type_label]
if PROBLEM_OPTIONS[problem_label]:
    params["problem_observed"] = PROBLEM_OPTIONS[problem_label]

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
                "ID": w["id"],
                "Issued": _fmt_ts(w["issued_at_utc"]),
                "Warning": _label(w["warning_type"]),
                "Deal ID": w["deal_id"],
                "Problem observed": "Yes" if w["problem_observed"] else "No",
                "Problem at": _fmt_ts(w["problem_at_utc"]),
                "Lead (h)": _hours(w["lead_hours"]),
                "Reason": w["reason"],
            }
            for w in items
        ]),
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("No warnings match these filters.")

b1, b2, b3 = st.columns([1, 3, 1])
if b1.button("Previous", disabled=offset == 0):
    st.session_state["warnings_offset"] = max(0, offset - PAGE_SIZE)
    st.rerun()

if total:
    b2.caption(f"Showing {offset + 1}–{offset + len(items)} of {total:,}")
else:
    b2.caption("No results")

if b3.button("Next", disabled=offset + PAGE_SIZE >= total):
    st.session_state["warnings_offset"] = offset + PAGE_SIZE
    st.rerun()

# ---------- Detail ----------

section("Warning detail")

if not items:
    st.caption("Select a filter that returns warnings to see details.")
    st.stop()

options = {
    f"#{w['id']} · {_label(w['warning_type'])} · deal {w['deal_id']}": w["id"]
    for w in items
}
chosen = st.selectbox("Choose a warning from this page", list(options))
warning_id = options[chosen]

try:
    w = api_client.get(f"/warnings/{warning_id}")
except ApiError as err:
    st.error(err.message)
    st.stop()

info = WARNING_INFO.get(w["warning_type"], {})

c1, c2, c3 = st.columns(3)
c1.metric("Warning", info.get("label", w["warning_type"]))
c2.metric("Problem observed", "Yes" if w["problem_observed"] else "No")
c3.metric("Lead (h)", _hours(w["lead_hours"]))

st.markdown(f"**When it fires:** {info.get('timing', '—')}")
st.markdown(f"**Measured against:** {w['outcome_label']}")
st.markdown(f"**Reason recorded:** {w['reason']}")
st.markdown(f"**Problem time:** {_fmt_ts(w['problem_at_utc'])}")
st.markdown(f"**Actor response:** {w['actor_response']}")
st.markdown(f"**Recipient:** {w['recipient']}")

deal = w["deal"]
st.markdown("**Deal**")
d1, d2, d3, d4 = st.columns(4)
d1.metric("Deal ID", f"{deal['id']:,}")
d2.metric("Amount", f"SAR {deal['amount_sar']:,.2f}")
d3.metric("Customer ID", f"{deal['customer_id']:,}")
d4.metric("Store ID", f"{deal['store_id']:,}")

st.caption(
    f"Created {_fmt_ts(deal['created_at_utc'])}. "
    f"Promised {_fmt_ts(deal['promised_delivery_at_utc'])}. "
    f"Closed {_fmt_ts(deal['closed_at_utc'])}."
)