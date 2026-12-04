"""
Event dictionary for the deal lifecycle.
Source: technical_roadmap version 2, section 4 (Event Model).
Event names are stored as their string values, matching the
v1 convention (native_enum=False).
"""
from enum import Enum


class Stage(str, Enum):
    ORDER = "order"
    STORE = "store"
    DISPATCH = "dispatch"
    DELIVERY = "delivery"
    RETURN = "return"
    CUSTOMER = "customer"


class EventType(str, Enum):
    # Order
    ORDER_CREATED = "order_created"
    PAYMENT_AUTHORIZED = "payment_authorized"
    PAYMENT_FAILED = "payment_failed"

    # Store
    STORE_ACCEPTED = "store_accepted"
    STORE_REJECTED = "store_rejected"
    PACKING_STARTED = "packing_started"
    PACKED = "packed"
    STOCK_CONFIRMED = "stock_confirmed"

    # Dispatch
    DISPATCHED = "dispatched"
    HANDED_TO_CARRIER = "handed_to_carrier"

    # Delivery
    IN_TRANSIT = "in_transit"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERY_ATTEMPTED = "delivery_attempted"
    DELIVERED = "delivered"
    DELIVERY_FAILED = "delivery_failed"

    # Return
    RETURNED_TO_STORE = "returned_to_store"
    REFUND_REQUESTED = "refund_requested"
    REFUND_INITIATED = "refund_initiated"
    REFUND_COMPLETED = "refund_completed"

    # Customer
    CANCELLATION_REQUESTED = "cancellation_requested"
    CANCELLED_BEFORE_DISPATCH = "cancelled_before_dispatch"
    CANCELLED_AFTER_DISPATCH = "cancelled_after_dispatch"
    FEE_CHARGED = "fee_charged"
    DELIVERY_CONFIRMED = "delivery_confirmed"


EVENT_STAGE: dict[EventType, Stage] = {
    EventType.ORDER_CREATED: Stage.ORDER,
    EventType.PAYMENT_AUTHORIZED: Stage.ORDER,
    EventType.PAYMENT_FAILED: Stage.ORDER,

    EventType.STORE_ACCEPTED: Stage.STORE,
    EventType.STORE_REJECTED: Stage.STORE,
    EventType.PACKING_STARTED: Stage.STORE,
    EventType.PACKED: Stage.STORE,
    EventType.STOCK_CONFIRMED: Stage.STORE,

    EventType.DISPATCHED: Stage.DISPATCH,
    EventType.HANDED_TO_CARRIER: Stage.DISPATCH,

    EventType.IN_TRANSIT: Stage.DELIVERY,
    EventType.OUT_FOR_DELIVERY: Stage.DELIVERY,
    EventType.DELIVERY_ATTEMPTED: Stage.DELIVERY,
    EventType.DELIVERED: Stage.DELIVERY,
    EventType.DELIVERY_FAILED: Stage.DELIVERY,

    EventType.RETURNED_TO_STORE: Stage.RETURN,
    EventType.REFUND_REQUESTED: Stage.RETURN,
    EventType.REFUND_INITIATED: Stage.RETURN,
    EventType.REFUND_COMPLETED: Stage.RETURN,

    EventType.CANCELLATION_REQUESTED: Stage.CUSTOMER,
    EventType.CANCELLED_BEFORE_DISPATCH: Stage.CUSTOMER,
    EventType.CANCELLED_AFTER_DISPATCH: Stage.CUSTOMER,
    EventType.FEE_CHARGED: Stage.CUSTOMER,
    EventType.DELIVERY_CONFIRMED: Stage.CUSTOMER,
}