import api_client
import pandas as pd
import plotly.express as px
import streamlit as st
from api_client import ApiError
from backend_status import wait_for_backend
from i18n import apply_language_style, render_language_selector, t
from theme import inject_theme
from i18n import apply_language_style, render_language_selector, t, t_optional

from config import (
    BAND_COLORS,
    DEFAULT_HIGH_MIN,
    DEFAULT_MEDIUM_MIN,
    FRAUD_HIGH_MIN,
    FRAUD_MEDIUM_MIN,
)

BAND_OPTIONS = ["Any", "low", "medium", "high"]

# Temporary identities (Phase 3, section 4.7). Labels are i18n keys.
# IDs confirmed from seed_users.py.
ADMIN_CHOICES = {
    "admin.choice_admin": {"id": "1", "role": "admin"},
    "admin.choice_viewer": {"id": "2", "role": "viewer"},
}

FEEDBACK_KEY = "action_feedback"
PENDING_KEY = "pending_action"
NOTE_MAX_CHARS = 2000

# (button label key, endpoint suffix, success message key)
CUSTOMER_ACTIONS = [
    ("action.freeze", "freeze", "feedback.frozen"),
    ("action.unfreeze", "unfreeze", "feedback.unfrozen"),
    ("action.flag_review", "flag-review", "feedback.flagged"),
]

STORE_ACTIONS = [
    ("action.approve_store", "approve", "stores.approved"),
    ("action.reject_store", "reject", "stores.rejected"),
    ("action.flag_review", "flag-review", "stores.flagged"),
]

ACTION_LABEL_KEYS = {
    "freeze": "action.freeze",
    "unfreeze": "action.unfreeze",
    "approve": "action.approve",
    "reject": "action.reject",
    "flag_review": "action.flag_review",
    "add_note": "action.add_note",
}

REASON_KEYS = {
    "address_not_found": "shipfail.address_not_found",
    "recipient_unavailable": "shipfail.recipient_unavailable",
    "refused_by_customer": "shipfail.refused_by_customer",
}


def band_option_label(value: str) -> str:
    """Display text for a band filter option. Use as format_func."""
    if value == "Any":
        return t("common.any")
    return t(f"band.{value}")


def render_sidebar() -> None:
    """Shared sidebar. Call at the top of every page, before any other output."""
    inject_theme()
    apply_language_style()
    st.sidebar.title(t("app.title"))
    render_language_selector()
    label = st.sidebar.selectbox(
        t("sidebar.acting_as"),
        list(ADMIN_CHOICES),
        index=0,
        format_func=t,
    )
    identity = ADMIN_CHOICES[label]
    st.session_state["admin_id"] = identity["id"]
    st.session_state["admin_role"] = identity["role"]
    st.sidebar.caption(t("sidebar.temp_identity"))
    wait_for_backend()


def is_admin() -> bool:
    return st.session_state.get("admin_role") == "admin"


def band_badge(band: str | None) -> str:
    """HTML badge for a risk band. Use with st.markdown(..., unsafe_allow_html=True)."""
    if not band:
        return "—"
    color = BAND_COLORS.get(band, "#616161")
    return (
        f'<span style="background:{color};color:white;'
        f'padding:2px 10px;border-radius:4px;">{t(f"band.{band}")}</span>'
    )


def fmt_score(value: float | None) -> str:
    return "—" if value is None else f"{value:.1f}"


def fmt_date(value: str | None) -> str:
    if not value:
        return "—"
    return pd.to_datetime(value).strftime("%Y-%m-%d")


def fmt_money(value: float | None) -> str:
    return "—" if value is None else f"SAR {value:,.2f}"


def show_feedback() -> None:
    """Show the result of the last action once, then clear it."""
    feedback = st.session_state.pop(FEEDBACK_KEY, None)
    if feedback:
        kind, key = feedback
        getattr(st, kind)(t(key))


def _fmt_timestamp(value: str | None) -> str:
    if not value:
        return "—"
    return pd.to_datetime(value).strftime("%Y-%m-%d %H:%M")


def render_history(entity_path: str, limit: int = 50) -> None:
    """
    Recent actions and notes for one customer or store, newest first.
    entity_path example: "/customers/12"
    """
    st.markdown(f"**{t('history.title')}**")
    try:
        page = api_client.get(f"{entity_path}/actions", params={"limit": limit})
    except ApiError as err:
        st.error(err.message)
        return

    items = page["items"]
    if not items:
        st.caption(t("history.none"))
        return

    rows = []
    for a in items:
        key = ACTION_LABEL_KEYS.get(a["action_type"])
        rows.append({
            t("col.when"): _fmt_timestamp(a["created_at"]),
            t("col.action"): t(key) if key else a["action_type"],
            t("col.admin_id"): a["admin_id"],
            t("col.reason_note"): a["reason"],
        })

    st.dataframe(pd.DataFrame(rows), hide_index=True)

    if page["total"] > len(items):
        st.caption(t("history.more", shown=len(items), total=page["total"]))


def render_score_history(entity_type: str, entity_id: int) -> None:
    """
    Fraud and default score over time for one customer or store.
    entity_type is "customer" or "store".
    """
    st.markdown(f"**{t('section.score_history')}**")
    try:
        history = api_client.get(f"/scores/history/{entity_type}/{entity_id}")
    except ApiError as err:
        st.error(err.message)
        return

    points = history["points"]
    if not points:
        st.caption(t("history.none"))
        return

    df = pd.DataFrame(points)
    df["computed_at"] = pd.to_datetime(df["computed_at"], format="ISO8601", errors="coerce")

    long = df.melt(
        id_vars=["computed_at", "model_version"],
        value_vars=["fraud_score", "default_score"],
        var_name="Risk",
        value_name="Score",
    )
    long["Risk"] = long["Risk"].map({
        "fraud_score": t("risk.fraud"),
        "default_score": t("risk.default"),
    })

    fig = px.line(
        long,
        x="computed_at",
        y="Score",
        color="Risk",
        markers=True,
        hover_data=["model_version"],
        labels={"computed_at": t("chart.computed_at"), "Score": t("chart.score")},
    )
    fig.update_yaxes(range=[0, 100])
    # Fraud lines are dotted, default lines are dashed.
    fig.add_hline(
        y=FRAUD_MEDIUM_MIN, line_dash="dot", line_color=BAND_COLORS["medium"],
        annotation_text=t("chart.fraud_medium", n=FRAUD_MEDIUM_MIN),
        annotation_position="top left",
    )
    fig.add_hline(
        y=FRAUD_HIGH_MIN, line_dash="dot", line_color=BAND_COLORS["high"],
        annotation_text=t("chart.fraud_high", n=FRAUD_HIGH_MIN),
        annotation_position="top left",
    )
    fig.add_hline(
        y=DEFAULT_MEDIUM_MIN, line_dash="dash", line_color=BAND_COLORS["medium"],
        annotation_text=t("chart.default_medium"),
        annotation_position="bottom left",
    )
    fig.add_hline(
        y=DEFAULT_HIGH_MIN, line_dash="dash", line_color=BAND_COLORS["high"],
        annotation_text=t("chart.default_high"),
        annotation_position="bottom left",
    )
    st.plotly_chart(fig, use_container_width=True)

    if len(points) == 1:
        st.caption(t("score.one_run"))

    if any(p["model_version"].startswith("placeholder") for p in points):
        st.warning(t("score.placeholder_history"))


def _run_action(path: str, reason: str, success_key: str, clear_keys: list[str]) -> None:
    """Send the action to the API. Called only after the admin confirms."""
    try:
        result = api_client.post(
            path,
            st.session_state.get("admin_id"),
            {"reason": reason.strip()},
        )
    except ApiError as err:
        st.error(err.message)
        return

    # Phase 3 returns changed: false for idempotent no-ops.
    if result.get("changed", True):
        st.session_state[FEEDBACK_KEY] = ("success", success_key)
    else:
        st.session_state[FEEDBACK_KEY] = ("info", "feedback.no_change")

    # Clear the reason box only after a successful request.
    for key in clear_keys:
        st.session_state.pop(key, None)
    st.rerun()


def _request_action(
    pending_key: str,
    path: str,
    reason: str,
    label_key: str,
    success_key: str,
    clear_keys: list[str],
) -> None:
    """Validate the reason and store the request. Nothing is sent yet."""
    if len(reason.strip()) < 3:
        st.warning(t("reason.too_short"))
        return
    # Only one request can be pending at a time.
    st.session_state[PENDING_KEY] = {
        "key": pending_key,
        "path": path,
        "reason": reason.strip(),
        "label_key": label_key,
        "success_key": success_key,
        "clear_keys": clear_keys,
    }


def _confirm_block(pending_key: str) -> None:
    """Shows the confirmation for this action, if one is pending."""
    pending = st.session_state.get(PENDING_KEY)
    if not pending or pending["key"] != pending_key:
        return

    st.warning(
        f"**{t('confirm.title', label=t(pending['label_key']))}**\n\n"
        f"{t('confirm.reason')}: {pending['reason']}\n\n"
        f"{t('confirm.recorded')}"
    )
    c1, c2 = st.columns(2)
    if c1.button(
        t("confirm.yes"),
        key=f"confirm_{pending_key}",
        type="primary",
        disabled=not is_admin(),
    ):
        st.session_state.pop(PENDING_KEY, None)
        _run_action(
            pending["path"], pending["reason"], pending["success_key"], pending["clear_keys"]
        )
    if c2.button(t("confirm.cancel"), key=f"cancel_{pending_key}"):
        st.session_state.pop(PENDING_KEY, None)
        st.rerun()


def render_actions(entity_path: str, actions: list[tuple[str, str, str]]) -> None:
    """
    One expander per action. Review, then confirm. Nothing runs without confirmation.
    actions: (label key, endpoint suffix, success message key) tuples.
    entity_path example: "/customers/12"
    """
    st.markdown(f"**{t('section.admin_actions')}**")
    if not is_admin():
        st.caption(t("viewer.actions_caption"))

    cols = st.columns(len(actions))
    for col, (label_key, suffix, success_key) in zip(cols, actions):
        label = t(label_key)
        key = f"{entity_path}/{suffix}"
        reason_key = f"reason_{key}"
        with col.expander(label):
            st.text_area(t("reason.label"), key=reason_key)
            if st.button(
                t("review.button", label=label),
                key=f"review_{key}",
                disabled=not is_admin(),
            ):
                _request_action(
                    key, key, st.session_state.get(reason_key, ""),
                    label_key, success_key, clear_keys=[reason_key],
                )
            _confirm_block(key)


def render_note_form(entity_path: str) -> None:
    """
    Free-text note with the same review and confirm steps as other actions.
    Sent as the 'reason' field, because ReasonBody has no separate note field.
    """
    st.markdown(f"**{t('note.title')}**")
    if not is_admin():
        st.caption(t("viewer.notes_caption"))

    key = f"{entity_path}/notes"
    note_key = f"note_{entity_path}"
    st.text_area(
        t("note.label", max=NOTE_MAX_CHARS),
        key=note_key,
        max_chars=NOTE_MAX_CHARS,
    )
    if st.button(t("note.review"), key=f"review_{key}", disabled=not is_admin()):
        _request_action(
            key, key, st.session_state.get(note_key, ""),
            "action.add_note", "feedback.note_saved", clear_keys=[note_key],
        )
    _confirm_block(key)


UNSCORED_COLOR = "#9e9e9e"


def style_bands(df: pd.DataFrame, columns: list[str]):
    """
    Colors band cells and shows translated band names.
    The cell values must stay as band keys ("low", "medium", "high"), because
    the colors are matched on those keys. Use the result with st.dataframe.
    Do not also pass hide_index.
    """
    def _css(value) -> str:
        color = BAND_COLORS.get(str(value).lower())
        if color is None:
            return ""
        return f"background-color: {color}; color: white; font-weight: 600"

    def _text(value) -> str:
        return t(f"band.{str(value).lower()}")

    return (
        df.style
        .map(_css, subset=columns)
        .format(_text, subset=columns, na_rep=t("band.unscored"))
        .hide(axis="index")
    )


def _txn_label(group: str, value) -> str:
    """Translate a method, status, failure reason, or payment event.

    Keys are built as "<group>.<value>", for example "txn.method.card"
    or "event.late". Unknown values fall back to the English text, title-cased.
    """
    fallback = str(value).replace("_", " ").title()
    return t_optional(f"{group}.{value}", fallback)


def render_transaction_timeline(entity_path: str, limit: int = 50) -> None:
    """
    Transactions (table) and their payment events (timeline chart).
    entity_path example: "/customers/12"
    """
    st.markdown(f"**{t('txn.title')}**")
    try:
        page = api_client.get(f"{entity_path}/transactions", params={"limit": limit})
    except ApiError as err:
        st.error(err.message)
        return

    items = page["items"]
    if not items:
        st.caption(t("txn.none"))
        return

    col_occurred = t("txn.occurred")
    col_event = t("txn.event")
    col_axis = t("txn.transaction_axis")

    rows = []
    event_rows = []
    for txn in items:
        rows.append({
            t("col.when"): pd.to_datetime(txn["timestamp"]).strftime("%Y-%m-%d %H:%M"),
            t("txn.transaction_id"): txn["id"],
            t("col.deal_id"): txn["deal_id"],
            t("col.amount"): fmt_money(txn["amount_sar"]),
            t("txn.method"): _txn_label("method", txn["method"]),
            t("col.status"): _txn_label("status", txn["status"]),
            t("txn.failure"): _txn_label("failure", txn["failure_reason"]) if txn["failure_reason"] else "—",
            t("txn.event_count"): len(txn["events"]),
        })
        for e in txn["events"]:
            event_rows.append({
                col_axis: f"#{txn['id']}",
                col_occurred: pd.to_datetime(e["occurred_at"]),
                col_event: _txn_label("event", e["event_type"]),
            })

    st.dataframe(pd.DataFrame(rows), hide_index=True)

    if not event_rows:
        st.caption(t("txn.no_events"))
        return

    events_df = pd.DataFrame(event_rows)
    # Keep transactions in the same order as the table (newest at the top).
    order = [f"#{txn['id']}" for txn in items]
    fig = px.scatter(
        events_df,
        x=col_occurred,
        y=col_axis,
        color=col_event,
        category_orders={col_axis: list(reversed(order))},
        hover_data=[col_event],
    )
    fig.update_traces(marker=dict(size=10))
    fig.update_layout(height=max(250, 40 * len(order) + 120), yaxis_title=col_axis)
    st.plotly_chart(fig, use_container_width=True)

    if page["total"] > len(items):
        st.caption(t("txn.more", shown=len(items), total=page["total"]))

def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def render_shipment_stats(customer_id: int) -> None:
    """Observed shipment history for one customer. Past counts only, no predictions."""
    st.markdown(f"**{t('ship.title')}**")
    try:
        s = api_client.get(f"/customers/{customer_id}/shipments/summary")
    except ApiError as err:
        st.error(err.message)
        return

    if s["shipments"] == 0:
        st.caption(t("ship.none"))
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(t("ship.shipments"), f"{s['shipments']:,}")
    c2.metric(t("ship.first_attempt"), _pct(s["first_attempt_success_rate"]))
    c3.metric(t("ship.on_time"), _pct(s["delivered_on_time_rate"]))
    c4.metric(
        t("ship.store_returned"),
        f"{s['store_claimed_returned']:,} {t('common.of')} {s['store_claimed_total']:,}",
    )

    if s["median_delivery_days"] is not None:
        st.caption(t(
            "ship.median",
            delivery=s["median_delivery_days"],
            promised=s["median_promised_days"],
        ))

    if s["failure_reasons"]:
        st.dataframe(
            pd.DataFrame([
                {
                    t("col.reason"): t(REASON_KEYS[k]) if k in REASON_KEYS else k,
                    t("ship.failed_first"): v,
                }
                for k, v in s["failure_reasons"].items()
            ]),
            hide_index=True,
        )

    if s["low_sample"]:
        st.warning(t("ship.low_sample", n=s["ordinary_shipments"]))

    st.caption(t("ship.caption"))