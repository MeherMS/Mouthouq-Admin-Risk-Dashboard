import pandas as pd
import requests
import streamlit as st

from common import render_sidebar
from config import API_BASE_URL, API_KEY
from i18n import t
from theme import header, section

st.set_page_config(page_title=t("page.database"), layout="wide")
render_sidebar()

header(
    t("page.database"),
    subtitle=t("db.subtitle"),
    eyebrow=t("app.title"),
)


@st.cache_data(ttl=600, show_spinner=False)
def load_overview(base_url, api_key):
    response = requests.get(
        f"{base_url}/database/overview",
        headers={"X-API-Key": api_key},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def build_dot(data):
    lines = [
        "digraph G {",
        "  rankdir=LR;",
        '  graph [bgcolor="transparent", nodesep=0.4, ranksep=1.2];',
        '  node [shape=box, style="rounded,filled", fillcolor="#EAF2FB", '
        'color="#4A6FA5", fontname="Helvetica", fontsize=11];',
        '  edge [color="#4A6FA5", fontname="Helvetica", fontsize=9];',
    ]
    for table in data["tables"]:
        name = table["name"]
        title = table["title"]
        rows_text = t("db.graph_rows", count=f"{table['row_count']:,}")
        lines.append(f'  "{name}" [label="{title}\\n{rows_text}"];')
    for r in data["relations"]:
        lines.append(
            f'  "{r["from_table"]}" -> "{r["to_table"]}" [label="{r["column"]}"];'
        )
    for s in data["soft_links"]:
        for target in s["targets"]:
            lines.append(
                f'  "{s["from_table"]}" -> "{target}" '
                f'[label="{s["column"]}", style=dashed, color="#999999"];'
            )
    lines.append("}")
    return "\n".join(lines)


base_url = API_BASE_URL.rstrip("/")

try:
    with st.spinner(t("db.reading")):
        data = load_overview(base_url, API_KEY)
except requests.RequestException as exc:
    st.error(t("db.load_error", error=exc))
    st.stop()

st.caption(t("db.structure_read", time=data["generated_at"]))

# ---- Summary ----
summary = data["summary"]
c1, c2, c3, c4 = st.columns(4)
c1.metric(t("db.metric_tables"), summary["tables"])
c2.metric(t("db.metric_rows"), f"{summary['total_rows']:,}")
c3.metric(t("db.metric_links"), summary["relationships"])
c4.metric(t("db.metric_synthetic"), summary["synthetic_only_fields"])

st.info(t("db.synthetic_info"))

# ---- Diagram ----
section(t("db.connections_header"))
st.graphviz_chart(build_dot(data), use_container_width=True)
st.caption(t("db.connections_caption"))

# ---- Table cards ----
section(t("db.tables_header"))
st.write(t("db.tables_intro"))

for table in data["tables"]:
    label = t("db.table_expander", title=table["title"], count=f"{table['row_count']:,}")
    with st.expander(label):
        st.write(table["purpose"])
        df = pd.DataFrame(table["columns"]).rename(columns={
            "field": t("db.col_column"),
            "meaning": t("db.col_meaning"),
            "type": t("db.col_type"),
            "key": t("db.col_key"),
            "synthetic_only": t("db.col_synthetic"),
        })
        synthetic_col = t("db.col_synthetic")
        df[synthetic_col] = df[synthetic_col].map(
            {True: t("db.synthetic_yes"), False: ""}
        )
        st.dataframe(df, hide_index=True, use_container_width=True)

# ---- Key numbers ----
section(t("db.key_numbers_header"))
if data["headline"]:
    cols = st.columns(len(data["headline"]))
    for col, item in zip(cols, data["headline"]):
        col.metric(item["label"], item["value"])
else:
    st.write(t("db.no_headline"))

# ---- Statistics ----
section(t("db.patterns_header"))
st.write(t("db.patterns_intro"))
for stat in data["statistics"]:
    st.subheader(stat["title"])
    rows = stat.get("rows") or []
    if not rows:
        st.info(t("db.no_records"))
        continue
    df = pd.DataFrame(rows)
    if "label" not in df.columns:
        st.warning(t("db.unexpected_columns", columns=list(df.columns)))
        st.dataframe(df, hide_index=True, use_container_width=True)
        continue
    df = df.set_index("label")
    left, right = st.columns([2, 3])
    with left:
        st.dataframe(df, use_container_width=True)
    with right:
        st.bar_chart(df)

# ---- Recommendations ----
section(t("db.recs_header"))
st.markdown("\n".join(
    f"{i}. {t(f'db.rec_{i}')}" for i in range(1, 8)
))

# ---- Glossary ----
section(t("db.glossary_header"))
terms = [
    "customer", "store", "deal", "transaction", "payment_event",
    "risk_score", "fraud", "default", "band", "percentile", "synthetic",
]
glossary = pd.DataFrame(
    [
        (t(f"db.gloss_{key}_term"), t(f"db.gloss_{key}_meaning"))
        for key in terms
    ],
    columns=[t("db.col_term"), t("db.col_meaning")],
)
st.dataframe(glossary, hide_index=True, use_container_width=True)