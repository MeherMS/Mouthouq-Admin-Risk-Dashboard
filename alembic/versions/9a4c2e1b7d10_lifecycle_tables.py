"""add lifecycle tables and event_log append-only triggers

Revision ID: 9a4c2e1b7d10
Revises: 3df0be77f3a1
Create Date: 2026-11-30 10:00:00

"""
from alembic import op
import sqlalchemy as sa


revision = "9a4c2e1b7d10"
down_revision = "3df0be77f3a1"
branch_labels = None
depends_on = None


# Frozen copies of the enum values, so this migration never depends on app code.
EVENT_TYPES = (
    "order_created", "payment_authorized", "payment_failed",
    "store_accepted", "store_rejected", "packing_started", "packed", "stock_confirmed",
    "dispatched", "handed_to_carrier",
    "in_transit", "out_for_delivery", "delivery_attempted", "delivered", "delivery_failed",
    "returned_to_store", "refund_requested", "refund_initiated", "refund_completed",
    "cancellation_requested", "cancelled_before_dispatch", "cancelled_after_dispatch",
    "fee_charged", "delivery_confirmed",
)
ACTOR_TYPES = ("customer", "store", "carrier", "platform", "system")
WARNING_TYPES = (
    "store_not_accepting", "packing_delay", "dispatch_delay", "delivery_delay",
    "delivery_stuck", "rto_risk", "refund_anomaly", "cancellation_abuse", "fraud_signal",
)


def _enum(values, name):
    return sa.Enum(*values, name=name, native_enum=False, length=32, validate_strings=True)


def upgrade() -> None:
    op.create_table(
        "lifecycle_deals",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("amount_sar", sa.Numeric(12, 2), nullable=False),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("promised_delivery_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("grace_period_hours", sa.Integer(), nullable=False),
        sa.Column("cancel_fee_before_dispatch_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("cancel_fee_after_dispatch_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("closed_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("synthetic_scenario", sa.String(48), nullable=True),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_lifecycle_deals_customer_id", "lifecycle_deals", ["customer_id"]
    )
    op.create_index(
        "ix_lifecycle_deals_store_created", "lifecycle_deals",
        ["store_id", "created_at_utc"],
    )

    op.create_table(
        "event_log",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("deal_id", sa.Integer(), nullable=False),
        sa.Column("event_type", _enum(EVENT_TYPES, "event_type"), nullable=False),
        sa.Column("actor", _enum(ACTOR_TYPES, "actor_type"), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("occurred_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["deal_id"], ["lifecycle_deals.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_event_log_deal_time", "event_log", ["deal_id", "occurred_at_utc"])
    op.create_index("ix_event_log_event_type", "event_log", ["event_type"])
    op.create_index("ix_event_log_occurred_at_utc", "event_log", ["occurred_at_utc"])

    op.create_table(
        "store_stats",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("as_of_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_days", sa.Integer(), nullable=False),
        sa.Column("acceptance_minutes_median", sa.Float(), nullable=True),
        sa.Column("packing_minutes_median", sa.Float(), nullable=True),
        sa.Column("delay_rate", sa.Float(), nullable=True),
        sa.Column("rto_rate", sa.Float(), nullable=True),
        sa.Column("refund_rate", sa.Float(), nullable=True),
        sa.Column("mismatch_count", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("store_id", "as_of_utc", "window_days", name="uq_store_stats_window"),
    )

    op.create_table(
        "warning",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("deal_id", sa.Integer(), nullable=False),
        sa.Column("warning_type", _enum(WARNING_TYPES, "warning_type"), nullable=False),
        sa.Column("recipient", sa.String(32), nullable=False),
        sa.Column("issued_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("target_lead_minutes", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["deal_id"], ["lifecycle_deals.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_warning_deal_type", "warning", ["deal_id", "warning_type"])
    op.create_index("ix_warning_issued_at_utc", "warning", ["issued_at_utc"])

    op.create_table(
        "warning_outcome",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("warning_id", sa.Integer(), nullable=False),
        sa.Column("problem_occurred", sa.Boolean(), nullable=False),
        sa.Column("problem_occurred_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actor_acted", sa.Boolean(), nullable=False),
        sa.Column("actor_acted_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["warning_id"], ["warning.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_warning_outcome_warning_id", "warning_outcome", ["warning_id"], unique=True
    )

    # Append-only enforcement for event_log (roadmap section 4).
    op.execute("""
        CREATE TRIGGER event_log_block_update
        BEFORE UPDATE ON event_log
        BEGIN
            SELECT RAISE(ABORT, 'event_log is append-only');
        END;
    """)
    op.execute("""
        CREATE TRIGGER event_log_block_delete
        BEFORE DELETE ON event_log
        BEGIN
            SELECT RAISE(ABORT, 'event_log is append-only');
        END;
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS event_log_block_delete")
    op.execute("DROP TRIGGER IF EXISTS event_log_block_update")

    op.drop_table("warning_outcome")
    op.drop_table("warning")
    op.drop_table("store_stats")
    op.drop_table("event_log")
    op.drop_table("lifecycle_deals")