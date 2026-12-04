import html
import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

# ---------- Settings ----------
DEFAULT_DB = "data/lifecycle_v11.db"
PAGE_SIZE = 50
MAX_CATEGORIES = 30          # text columns with up to this many values get a bar chart
HISTOGRAM_LIMIT = 500_000    # max rows read for a numeric histogram
NUMERIC_HINTS = ("INT", "REAL", "FLOA", "DOUB", "NUM", "DEC")
TIME_HINTS = ("_at", "time", "date", "occurred")

st.set_page_config(page_title="Database viewer", layout="wide")


# ---------- Database access (read-only) ----------
def quote(name: str) -> str:
    """Quote an identifier so table and column names are always safe in SQL."""
    return '"' + name.replace('"', '""') + '"'


@st.cache_resource
def connect(path: str) -> sqlite3.Connection:
    # mode=ro: this viewer cannot change the database.
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(uri, uri=True, check_same_thread=False)


@st.cache_data
def get_tables(path: str) -> list:
    con = connect(path)
    rows = con.execute(
        "SELECT name FROM sqlite_master "
        "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [r[0] for r in rows]


@st.cache_data
def get_row_counts(path: str, tables: tuple) -> dict:
    con = connect(path)
    return {
        t: con.execute(f"SELECT COUNT(*) FROM {quote(t)}").fetchone()[0]
        for t in tables
    }


@st.cache_data
def get_schema(path: str, table: str):
    con = connect(path)
    cols = pd.read_sql_query(f"PRAGMA table_info({quote(table)})", con)
    fks = pd.read_sql_query(f"PRAGMA foreign_key_list({quote(table)})", con)
    return cols, fks


@st.cache_data
def column_profile(path: str, table: str) -> pd.DataFrame:
    con = connect(path)
    cols, _ = get_schema(path, table)
    total = con.execute(f"SELECT COUNT(*) FROM {quote(table)}").fetchone()[0]
    rows = []
    for name, typ in zip(cols["name"], cols["type"]):
        nulls, distinct = con.execute(
            f"SELECT SUM({quote(name)} IS NULL), COUNT(DISTINCT {quote(name)}) "
            f"FROM {quote(table)}"
        ).fetchone()
        nulls = nulls or 0
        rows.append({
            "column": name,
            "type": typ or "(none)",
            "distinct": distinct,
            "nulls": nulls,
            "null %": round(100 * nulls / total, 1) if total else 0.0,
        })
    return pd.DataFrame(rows)


@st.cache_data
def numeric_values(path: str, table: str, col: str) -> pd.DataFrame:
    con = connect(path)
    return pd.read_sql_query(
        f"SELECT {quote(col)} AS value FROM {quote(table)} "
        f"WHERE {quote(col)} IS NOT NULL LIMIT {HISTOGRAM_LIMIT}",
        con,
    )


@st.cache_data
def monthly_counts(path: str, table: str, col: str) -> pd.DataFrame:
    con = connect(path)
    return pd.read_sql_query(
        f"SELECT substr({quote(col)}, 1, 7) AS month, COUNT(*) AS rows "
        f"FROM {quote(table)} WHERE {quote(col)} IS NOT NULL "
        f"GROUP BY month ORDER BY month",
        con,
    )


@st.cache_data
def top_values(path: str, table: str, col: str, limit: int) -> pd.DataFrame:
    con = connect(path)
    df = pd.read_sql_query(
        f"SELECT CAST({quote(col)} AS TEXT) AS value, COUNT(*) AS rows "
        f"FROM {quote(table)} GROUP BY value ORDER BY rows DESC LIMIT ?",
        con,
        params=[limit],
    )
    df["value"] = df["value"].fillna("(null)")
    return df


# ---------- Views ----------
def show_overview(path: str, tables: list):
    counts = get_row_counts(path, tuple(tables))
    df = pd.DataFrame(
        {"table": list(counts.keys()), "rows": list(counts.values())}
    ).sort_values("rows", ascending=False)

    left, right = st.columns([1, 2])
    left.metric("Tables", len(tables))
    left.metric("Total rows", f"{df['rows'].sum():,}")
    left.dataframe(df, hide_index=True)

    fig = px.bar(df, x="rows", y="table", orientation="h", text="rows",
                 title="Rows per table")
    fig.update_layout(yaxis={"categoryorder": "total ascending"},
                      height=max(300, 32 * len(df) + 120))
    right.plotly_chart(fig, use_container_width=True)


def build_erd(path: str, tables: list):
    try:
        import graphviz
    except ImportError:
        st.info("Install the graphviz package to see the diagram: pip install graphviz")
        return

    g = graphviz.Digraph()
    g.attr(rankdir="LR")
    g.attr("node", fontname="Helvetica", fontsize="10")

    for t in tables:
        cols, _ = get_schema(path, t)
        rows = ""
        for _, c in cols.iterrows():
            name = html.escape(str(c["name"]))
            typ = html.escape(str(c["type"] or ""))
            key = " (PK)" if c["pk"] else ""
            rows += (
                f"<TR><TD PORT='{name}' ALIGN='LEFT'>{name}{key}</TD>"
                f"<TD ALIGN='LEFT'><FONT COLOR='gray40'>{typ}</FONT></TD></TR>"
            )
        label = (
            "<<TABLE BORDER='1' CELLBORDER='0' CELLSPACING='0' CELLPADDING='3'>"
            f"<TR><TD BGCOLOR='#dfe8f3' COLSPAN='2'><B>{html.escape(t)}</B></TD></TR>"
            f"{rows}</TABLE>>"
        )
        g.node(t, label=label, shape="plaintext")

    for t in tables:
        _, fks = get_schema(path, t)
        for _, fk in fks.iterrows():
            if fk["table"] not in tables:
                continue
            src = f"{t}:{fk['from']}"
            dst = f"{fk['table']}:{fk['to']}" if pd.notna(fk["to"]) else fk["table"]
            g.edge(src, dst)

    try:
        st.graphviz_chart(g)
    except Exception as e:
        st.warning(f"Could not draw the diagram ({e}). Is the Graphviz program installed?")


def show_schema(path: str, tables: list, table: str):
    st.subheader("Database diagram")
    st.caption("Lines appear only where a foreign key is declared. "
               "Many v1 tables store IDs without a foreign key, so they show as isolated boxes.")
    build_erd(path, tables)

    st.subheader(f"Columns of {table}")
    cols, fks = get_schema(path, table)
    st.dataframe(cols, hide_index=True)
    if not fks.empty:
        st.markdown("**Foreign keys**")
        st.dataframe(fks, hide_index=True)
    else:
        st.caption("No foreign keys declared on this table.")


def show_browser(path: str, table: str):
    cols, _ = get_schema(path, table)
    names = cols["name"].tolist()

    search = st.text_input("Search any column (text match)", "", key=f"search_{table}")
    where, params = "", []
    if search:
        where = " WHERE " + " OR ".join(f"CAST({quote(c)} AS TEXT) LIKE ?" for c in names)
        params = [f"%{search}%"] * len(names)

    con = connect(path)
    total = con.execute(
        f"SELECT COUNT(*) FROM {quote(table)}{where}", params
    ).fetchone()[0]
    pages = max(1, -(-total // PAGE_SIZE))

    # The key includes the search text, so the page box resets when the search changes.
    page = st.number_input("Page", min_value=1, max_value=pages, value=1, step=1,
                           key=f"page_{table}_{search}")
    offset = (int(page) - 1) * PAGE_SIZE
    df = pd.read_sql_query(
        f"SELECT * FROM {quote(table)}{where} LIMIT ? OFFSET ?",
        con,
        params=params + [PAGE_SIZE, offset],
    )
    st.caption(f"{total:,} matching rows. Page {page} of {pages}.")
    st.dataframe(df, hide_index=True)


def show_columns(path: str, table: str):
    cols, _ = get_schema(path, table)
    profile = column_profile(path, table)

    st.subheader("Column profile")
    fig = px.bar(profile, x="column", y="null %", title="Share of empty values per column")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(profile, hide_index=True)

    st.subheader("Explore one column")
    col = st.selectbox("Column", cols["name"].tolist(), key=f"col_{table}")
    ctype = str(cols.set_index("name").loc[col, "type"] or "").upper()

    if any(h in col.lower() for h in TIME_HINTS) and not any(h in ctype for h in NUMERIC_HINTS):
        st.caption("Rows per month, from the first 7 characters of the value (YYYY-MM).")
        df = monthly_counts(path, table, col)
        if df.empty:
            st.info("No non-null values.")
        else:
            st.plotly_chart(px.bar(df, x="month", y="rows"), use_container_width=True)

    elif any(h in ctype for h in NUMERIC_HINTS):
        df = numeric_values(path, table, col)
        if df.empty:
            st.info("No non-null values.")
        else:
            if len(df) == HISTOGRAM_LIMIT:
                st.caption(f"Histogram uses the first {HISTOGRAM_LIMIT:,} non-null rows.")
            st.plotly_chart(px.histogram(df, x="value", nbins=50), use_container_width=True)
            st.dataframe(df["value"].describe().to_frame().T)

    else:
        prof_row = profile.set_index("column").loc[col]
        st.caption(f"{int(prof_row['distinct']):,} distinct values. Top {MAX_CATEGORIES} shown.")
        df = top_values(path, table, col, MAX_CATEGORIES)
        st.plotly_chart(px.bar(df, x="value", y="rows"), use_container_width=True)
        st.dataframe(df, hide_index=True)


# ---------- Main ----------
def main():
    st.title("Database viewer")

    with st.sidebar:
        db_path = st.text_input("Database file", DEFAULT_DB)

    if not Path(db_path).exists():
        st.error(f"File not found: {db_path}. Run this from the project folder, "
                 f"or change the path in the sidebar.")
        st.stop()

    tables = get_tables(db_path)
    if not tables:
        st.warning("This file has no tables.")
        st.stop()

    with st.sidebar:
        table = st.selectbox("Table", tables)
        st.caption("Opened read-only. Nothing in this file is changed.")
        st.caption("If you regenerate the database, press C and choose Clear cache.")

    tab_overview, tab_schema, tab_browse, tab_columns = st.tabs(
        ["Overview", "Schema", "Browse rows", "Explore columns"]
    )
    with tab_overview:
        show_overview(db_path, tables)
    with tab_schema:
        show_schema(db_path, tables, table)
    with tab_browse:
        show_browser(db_path, table)
    with tab_columns:
        show_columns(db_path, table)


main()