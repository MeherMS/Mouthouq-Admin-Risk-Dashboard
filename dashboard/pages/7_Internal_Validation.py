import pandas as pd
import streamlit as st

import api_client
from api_client import ApiError
from common import render_sidebar
from i18n import t, t_optional
from theme import header, notice, section

st.set_page_config(page_title=t("page.validation"), layout="wide")
render_sidebar()


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def _warning_label(value: str) -> str:
    """Translated warning type. Falls back to the English name if the key is missing."""
    return t_optional(f"warn.type.{value}", value.replace("_", " ").capitalize())


def _expected_label(row: dict) -> str:
    if row["expected_warning"]:
        return _warning_label(row["expected_warning"])
    return t("validation.none_rule") if row["mapped"] else t("validation.unmapped_value")


header(
    t("page.validation"),
    subtitle=t("validation.subtitle"),
    eyebrow=t("validation.eyebrow"),
)

notice(t("validation.notice"))

try:
    rows = api_client.get("/validation/scenarios")
except ApiError as err:
    st.error(err.message)
    st.stop()

unmapped = [r["scenario"] for r in rows if not r["mapped"]]
if unmapped:
    st.error(t("validation.unmapped", names=", ".join(unmapped)))

# ---------- Scenario table ----------

section(t("validation.scenarios_header"))

st.dataframe(
    pd.DataFrame([
        {
            t("col.scenario"): r["scenario"],
            t("col.mapped"): t("common.yes") if r["mapped"] else t("common.no"),
            t("col.deals"): f"{r['deals']:,}",
            t("col.share"): _pct(r["share"]),
            t("col.expected_warning"): _expected_label(r),
            t("col.expected_hit_rate"): _pct(r["expected_hit_rate"]),
            t("col.any_warning_rate"): _pct(r["any_warning_rate"]),
        }
        for r in rows
    ]),
    hide_index=True,
    use_container_width=True,
)

st.caption(t("validation.hit_caption"))
st.caption(t("validation.fp_caption"))

# ---------- Warnings by scenario ----------

section(t("validation.by_scenario_header"))

long_rows = [
    {
        t("col.scenario"): r["scenario"],
        t("col.expected_warning"): _warning_label(w["warning_type"]),
        t("col.deals"): w["deals"],
    }
    for r in rows
    for w in r["warnings"]
]

if long_rows:
    pivot = (
        pd.DataFrame(long_rows)
        .pivot_table(
            index=t("col.scenario"),
            columns=t("col.expected_warning"),
            values=t("col.deals"),
            aggfunc="sum",
            fill_value=0,
        )
    )
    st.dataframe(pivot, use_container_width=True)
    st.caption(t("validation.pivot_caption"))
else:
    st.info(t("validation.no_warnings"))

# ---------- Scope note ----------

section(t("validation.not_shown_header"))
st.markdown(t("validation.not_shown"))