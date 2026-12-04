import pandas as pd
import streamlit as st

import api_client
from api_client import ApiError
from common import render_sidebar
from theme import header, notice, section

st.set_page_config(page_title="Internal: Validation", layout="wide")
render_sidebar()


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def _label(value: str | None) -> str:
    if value is None:
        return "None"
    return value.replace("_", " ").capitalize()


header(
    "Internal: validation",
    subtitle="Generator scenarios compared with the warnings the detector issued. Internal use only.",
    eyebrow="Internal only",
)

notice(
    "<strong>Internal. Synthetic data only.</strong> This page shows the generator's scenario "
    "labels, which are the answer key. Do not present it as evidence of model performance."
)

try:
    rows = api_client.get("/validation/scenarios")
except ApiError as err:
    st.error(err.message)
    st.stop()

unmapped = [r["scenario"] for r in rows if not r["mapped"]]
if unmapped:
    st.error(
        "These scenario names are not in the expected-warning map: "
        + ", ".join(unmapped)
        + ". Check the names in validation_queries.py against the database."
    )

# ---------- Scenario table ----------

section("Scenarios and expected warnings")

st.dataframe(
    pd.DataFrame([
        {
            "Scenario": r["scenario"],
            "Mapped": "Yes" if r["mapped"] else "No",
            "Deals": f"{r['deals']:,}",
            "Share": _pct(r["share"]),
            "Expected warning": (
                _label(r["expected_warning"]) if r["expected_warning"]
                else ("None (no rule expected)" if r["mapped"] else "Unmapped")
            ),
            "Expected hit rate": _pct(r["expected_hit_rate"]),
            "Any-warning rate": _pct(r["any_warning_rate"]),
        }
        for r in rows
    ]),
    hide_index=True,
    use_container_width=True,
)

st.caption(
    "Expected hit rate: the share of this scenario's deals that received the expected warning "
    "type at any time. Timing is not checked here. Recall of problems that never received a "
    "warning is computed by scripts.phase2_report."
)
st.caption(
    "Any-warning rate on the happy-path row is the false-positive rate: deals with no problem "
    "that still received a warning."
)

# ---------- Warnings by scenario ----------

section("Deals receiving each warning type, by scenario")

long_rows = [
    {"Scenario": r["scenario"], "Warning": _label(t["warning_type"]), "Deals": t["deals"]}
    for r in rows
    for t in r["warnings"]
]

if long_rows:
    pivot = (
        pd.DataFrame(long_rows)
        .pivot_table(index="Scenario", columns="Warning", values="Deals",
                     aggfunc="sum", fill_value=0)
    )
    st.dataframe(pivot, use_container_width=True)
    st.caption(
        "Each cell counts distinct deals. A deal can receive more than one warning type, "
        "so the row totals can exceed the scenario's deal count."
    )
else:
    st.info("No warnings found.")

# ---------- Scope note ----------

section("What this page does not show")
st.markdown(
    "- Actor response. It is not measured for any warning.\n"
    "- Recall of unwarned problems. That is in `scripts.phase2_report`.\n"
    "- Whether the expected-warning map is correct. It is design intent and needs product sign-off."
)