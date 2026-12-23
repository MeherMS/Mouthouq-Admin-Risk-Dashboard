import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from api_client import ApiError, get
from common import render_sidebar
from config import BAND_COLORS
from i18n import t, t_optional
from theme import header, notice, section

GRAY = "#9e9e9e"
ENTITY_OPTIONS = ["customer", "store"]
COLOR_OPTIONS = ["fraud_band", "default_band"]
BAND_ORDER = [
    ("high", "high"),
    ("medium", "medium"),
    ("low", "low"),
    (None, "unscored"),
]

st.set_page_config(page_title=t("page.map"), layout="wide")
render_sidebar()

header(
    t("page.map"),
    subtitle=t("map.caption"),
    eyebrow=t("app.title"),
)


@st.cache_data(ttl=300)
def load_points(entity: str) -> dict:
    return get("/map/points", params={"entity": entity})


@st.cache_data(ttl=300)
def load_flows() -> dict:
    return get("/map/shipment-flows")


def entity_label(value: str) -> str:
    return t("map.legend_customers") if value == "customer" else t("map.legend_stores")


def color_label(value: str) -> str:
    return t("map.color_fraud") if value == "fraud_band" else t("map.color_default")


def band_text(band: str | None) -> str:
    """Translated band name. Unscored values show the unscored label."""
    if band is None:
        return t("band.unscored")
    return t_optional(f"band.{band}", band)


def hover_text(p: dict) -> str:
    fraud = band_text(p["fraud_band"]) if p["fraud_band"] else t("map.hover_unscored")
    default = band_text(p["default_band"]) if p["default_band"] else t("map.hover_unscored")
    return f"{p['city']}<br>" + t("map.hover_city", fraud=fraud, default=default)


controls = st.columns([1, 1, 1])
with controls[0]:
    entity = st.radio(
        t("map.show"),
        ENTITY_OPTIONS,
        format_func=entity_label,
        horizontal=True,
    )
with controls[1]:
    color_by = st.radio(
        t("map.color_by"),
        COLOR_OPTIONS,
        format_func=color_label,
        horizontal=True,
    )
with controls[2]:
    show_lines = st.checkbox(t("map.show_lines"), value=False)

try:
    data = load_points(entity)
    flows = load_flows()
except ApiError as e:
    st.error(e.message)
    st.stop()

points = data["points"]

if entity == "store":
    notice(t("map.store_unscored"))

versions = {p["model_version"] for p in points if p["model_version"]}
if any(v.startswith("placeholder") for v in versions):
    st.warning(t("map.placeholder"))

fig = go.Figure()

# Shipment lines first, so the points sit on top of them.
if show_lines:
    centers = flows["city_centers"]
    max_n = max((f["shipments"] for f in flows["flows"]), default=1)
    for f in flows["flows"]:
        o = centers[f["origin_city"]]
        d = centers[f["destination_city"]]
        width = 1 + 6 * f["shipments"] / max_n
        origin = t_optional(f"city.{f['origin_city']}", f["origin_city"])
        destination = t_optional(f"city.{f['destination_city']}", f["destination_city"])
        fig.add_trace(go.Scattermap(
            lat=[o[0], d[0]],
            lon=[o[1], d[1]],
            mode="lines",
            line=dict(width=width, color="rgba(60,90,160,0.45)"),
            text=t(
                "map.flow_hover",
                origin=origin,
                destination=destination,
                n=f["shipments"],
                rate=f"{f['first_attempt_success_rate']:.1%}",
            ),
            hoverinfo="text",
            showlegend=False,
        ))

# Entity points, colored by the selected band.
for band, band_key in BAND_ORDER:
    subset = [p for p in points if p[color_by] == band]
    if not subset:
        continue
    fig.add_trace(go.Scattermap(
        lat=[p["lat"] for p in subset],
        lon=[p["lon"] for p in subset],
        mode="markers",
        marker=dict(
            size=7,
            color=BAND_COLORS.get(band, GRAY),
            opacity=0.7,
        ),
        name=f"{t(f'band.{band_key}')} ({len(subset)})",
        text=[hover_text(p) for p in subset],
        hoverinfo="text",
    ))

fig.update_layout(
    map=dict(
        style="open-street-map",
        center=dict(lat=24.5, lon=44.5),
        zoom=5,
    ),
    margin=dict(l=0, r=0, t=40, b=0),
    height=600,
    legend=dict(orientation="h", y=1.02, x=0),
)
st.plotly_chart(fig, use_container_width=True)

section(t("map.same_city_title"))
st.caption(t("map.same_city_caption"))
if flows["same_city"]:
    same = pd.DataFrame(flows["same_city"])[[
        "origin_city", "shipments", "delivered", "first_attempt_success_rate",
    ]].rename(columns={
        "origin_city": t("map.col_city"),
        "shipments": t("map.col_shipments"),
        "delivered": t("map.col_delivered"),
        "first_attempt_success_rate": t("map.col_first_attempt"),
    })
    same[t("map.col_city")] = same[t("map.col_city")].map(
        lambda c: t_optional(f"city.{c}", c)
    )
    same[t("map.col_first_attempt")] = same[t("map.col_first_attempt")].map(
        lambda x: f"{x:.1%}"
    )
    st.dataframe(same, hide_index=True, use_container_width=True)
else:
    st.write(t("map.same_city_none"))