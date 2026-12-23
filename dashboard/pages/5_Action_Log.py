import pandas as pd
import streamlit as st

import api_client
from api_client import ApiError
from common import render_sidebar
from i18n import t, t_optional
from theme import header, section

st.set_page_config(page_title=t("page.action_log"), layout="wide")
render_sidebar()

header(
    t("page.action_log"),
    subtitle=t("log.subtitle"),
    eyebrow=t("app.title"),
)

# Keys are label keys, values are sent to the API.
# Verify these values against EntityType and ActionType in app/models.py.
ENTITY_OPTIONS = {
    "common.any": None,
    "entity.customer": "customer",
    "entity.store": "store",
}
ACTION_OPTIONS = {
    "common.any": None,
    "action.freeze": "freeze",
    "action.unfreeze": "unfreeze",
    "action.approve": "approve",
    "action.reject": "reject",
    "action.flag_review": "flag_review",
    "action.add_note": "add_note",
}
ADMIN_OPTIONS = {
    "common.any": None,
    "admin.choice_admin": 1,
    "admin.choice_viewer": 2,
}

PAGE_SIZE = 50


def fmt_timestamp(value: str | None) -> str:
    if not value:
        return "—"
    return pd.to_datetime(value).strftime("%Y-%m-%d %H:%M")


# ---------- Filters ----------

f1, f2, f3, f4 = st.columns([1.5, 1.5, 1.5, 1.5])
entity_key = f1.selectbox(t("log.entity_filter"), list(ENTITY_OPTIONS), format_func=t)
action_key = f2.selectbox(t("col.action"), list(ACTION_OPTIONS), format_func=t)
admin_key = f3.selectbox(t("log.admin_filter"), list(ADMIN_OPTIONS), format_func=t)
entity_id = f4.number_input(t("log.entity_id"), min_value=0, value=0, step=1)

# Reset to the first page whenever a filter changes.
filters = (entity_key, action_key, admin_key, int(entity_id))
if st.session_state.get("log_filters") != filters:
    st.session_state["log_filters"] = filters
    st.session_state["log_offset"] = 0
offset = st.session_state.get("log_offset", 0)

params = {"limit": PAGE_SIZE, "offset": offset}
if ENTITY_OPTIONS[entity_key]:
    params["entity_type"] = ENTITY_OPTIONS[entity_key]
if ACTION_OPTIONS[action_key]:
    params["action_type"] = ACTION_OPTIONS[action_key]
if ADMIN_OPTIONS[admin_key] is not None:
    params["admin_id"] = ADMIN_OPTIONS[admin_key]
if entity_id > 0:
    params["entity_id"] = int(entity_id)

# ---------- List ----------

try:
    page = api_client.get("/actions", params=params)
except ApiError as err:
    st.error(err.message)
    st.stop()

items = page["items"]
total = page["total"]

if items:
    rows = []
    for a in items:
        entity_type = a["entity_type"]
        action_type = a["action_type"]
        rows.append({
            t("col.log_id"): a["id"],
            t("col.when"): fmt_timestamp(a["created_at"]),
            t("col.entity"): t_optional(f"entity.{entity_type}", entity_type.title()),
            t("col.entity_id"): a["entity_id"],
            t("col.action"): t_optional(f"action.{action_type}", action_type),
            t("col.admin_id"): a["admin_id"],
            t("col.reason"): a["reason"],
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
else:
    st.info(t("log.none"))

# ---------- Pagination ----------

b1, b2, b3 = st.columns([1, 3, 1])
if b1.button(t("pager.previous"), key="log_prev", disabled=offset == 0):
    st.session_state["log_offset"] = max(0, offset - PAGE_SIZE)
    st.rerun()

if total:
    b2.caption(t(
        "pager.showing",
        start=offset + 1,
        end=offset + len(items),
        total=total,
    ))
else:
    b2.caption(t("pager.no_results"))

if b3.button(t("pager.next"), key="log_next", disabled=offset + PAGE_SIZE >= total):
    st.session_state["log_offset"] = offset + PAGE_SIZE
    st.rerun()