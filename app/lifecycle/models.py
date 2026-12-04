"""
Lifecycle tables (roadmap v2, section 4).

Tables: lifecycle_deals, event_log, store_stats, warning, warning_outcome.
The v1 `deals` table is untouched. The roadmap's `deal` is named
`lifecycle_deals` to avoid confusion with it.
"""
import enum
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.lifecycle.events import EventType


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _enum(cls, name):
    """Store the enum value (e.g. 'store_accepted'), not the member name."""
    return Enum(
        cls,
        name=name,
        native_enum=False,
        values_callable=lambda e: [member.value for member in e],
        validate_strings=True,
        length=32,
    )


# ---------- Enums ----------

class ActorType(str, enum.Enum):
    CUSTOMER = "customer"
    STORE = "store"
    CARRIER = "carrier"
    PLATFORM = "platform"
    SYSTEM = "system"


class WarningType(str, enum.Enum):
    # Names from roadmap section 6.
    STORE_NOT_ACCEPTING = "store_not_accepting"
    PACKING_DELAY = "packing_delay"
    DISPATCH_DELAY = "dispatch_delay"
    DELIVERY_DELAY = "delivery_delay"
    DELIVERY_STUCK = "delivery_stuck"
    RTO_RISK = "rto_risk"
    REFUND_ANOMALY = "refund_anomaly"
    CANCELLATION_ABUSE = "cancellation_abuse"
    FRAUD_SIGNAL = "fraud_signal"


# ---------- Tables ----------

class LifecycleDeal(Base):
    __tablename__ = "lifecycle_deals"
    __table_args__ = (
        Index("ix_lifecycle_deals_store_created", "store_id", "created_at_utc"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"))
    amount_sar: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    # Null for deals with no delivery (for example, services).
    promised_delivery_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    grace_period_hours: Mapped[int] = mapped_column(Integer)

    # Fee terms, as percentages of amount_sar. Values set in Step 4.
    cancel_fee_before_dispatch_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    cancel_fee_after_dispatch_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2))

    closed_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # SYNTHETIC ONLY: the scenario that generated this deal (for example "rto_01").
    # Remove or isolate before real data is loaded.
    synthetic_scenario: Mapped[str | None] = mapped_column(String(48), nullable=True)


class EventLog(Base):
    """Append-only. SQLite triggers in the migration block UPDATE and DELETE."""
    __tablename__ = "event_log"
    __table_args__ = (
        Index("ix_event_log_deal_time", "deal_id", "occurred_at_utc"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    deal_id: Mapped[int] = mapped_column(ForeignKey("lifecycle_deals.id"))
    event_type: Mapped[EventType] = mapped_column(_enum(EventType, "event_type"), index=True)
    actor: Mapped[ActorType] = mapped_column(_enum(ActorType, "actor_type"))
    source: Mapped[str] = mapped_column(String(32))
    occurred_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True
    )
    payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class StoreStats(Base):
    """Rolling store statistics, one row per store, window and as-of time."""
    __tablename__ = "store_stats"
    __table_args__ = (
        UniqueConstraint("store_id", "as_of_utc", "window_days", name="uq_store_stats_window"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"))
    as_of_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_days: Mapped[int] = mapped_column(Integer)

    # Medians, in minutes, for the per-store timing adjustment (roadmap section 6).
    acceptance_minutes_median: Mapped[float | None] = mapped_column(Float, nullable=True)
    packing_minutes_median: Mapped[float | None] = mapped_column(Float, nullable=True)

    delay_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    rto_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    refund_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    mismatch_count: Mapped[int] = mapped_column(Integer, default=0)


class DealWarning(Base):
    """A warning the platform issued. Table name follows roadmap section 4."""
    __tablename__ = "warning"
    __table_args__ = (
        Index("ix_warning_deal_type", "deal_id", "warning_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    deal_id: Mapped[int] = mapped_column(ForeignKey("lifecycle_deals.id"))
    warning_type: Mapped[WarningType] = mapped_column(_enum(WarningType, "warning_type"))
    # Recipient values are not defined yet (Phase 0 open item). Stored as text for now.
    recipient: Mapped[str] = mapped_column(String(32))
    issued_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    reason: Mapped[str] = mapped_column(Text)
    target_lead_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)


class WarningOutcome(Base):
    """What happened after a warning. One outcome per warning."""
    __tablename__ = "warning_outcome"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    warning_id: Mapped[int] = mapped_column(
        ForeignKey("warning.id"), unique=True, index=True
    )
    problem_occurred: Mapped[bool] = mapped_column(Boolean)
    problem_occurred_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # NULL = not measured. True/False only when the actor's response is observable.
    actor_acted: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    actor_acted_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    recorded_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)