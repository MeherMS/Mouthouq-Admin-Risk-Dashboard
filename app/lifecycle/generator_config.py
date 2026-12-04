"""
Generator parameters for the lifecycle simulation (Steps 4a to 4c).

Phase 0 gives no numbers for grace periods, fees, processing times, or
scenario rates. Every value marked PROPOSED is a default for review.
"""
from datetime import datetime, timezone

SEED = 2026  # separate from the v1 seed (42), so v1 data does not change

# Simulation window (same end date as v1).
SIM_END_UTC = datetime(2026, 11, 15, tzinfo=timezone.utc)
SIM_DAYS = 365
DEAL_TAIL_DAYS = 30  # deals start at least this long before SIM_END so they can finish

# Physical-goods categories (Phase 1 shipment rule, unchanged).
PHYSICAL_CATEGORIES = frozenset({"electronics", "furniture", "fashion", "automotive"})

# Order amounts, SAR (PROPOSED).
AMOUNT_MEDIAN_SAR = 900.0
AMOUNT_SIGMA = 0.6
HIGH_VALUE_MEDIAN_SAR = 3000.0    # fraud_high_value_new (PROPOSED)

# Money terms (PROPOSED).
GRACE_PERIOD_HOURS = 24
CANCEL_FEE_BEFORE_DISPATCH_PCT = 5.00   # RF-04
CANCEL_FEE_AFTER_DISPATCH_PCT = 15.00   # RF-03

# Store-side processing, in store business minutes (PROPOSED).
ACCEPT_MEDIAN_MIN = 45
PACK_START_MIN = 10
PACK_MEDIAN_MIN = 90
TIME_SIGMA = 0.4  # spread of store processing times (lognormal)

# Carrier transit, in carrier business minutes (PROPOSED).
MINUTES_PER_TRANSIT_DAY = 540   # one full open day (09:00 to 18:00)
SAME_CITY_TRANSIT_DAYS = 1
CROSS_CITY_TRANSIT_DAYS = 2
TRANSIT_NOISE_LOW = 0.8         # actual transit = expected x a random factor in this range
TRANSIT_NOISE_HIGH = 1.2

# Promise given at order time (PROPOSED). Tightened in Step 4d: the buffer was
# 540 minutes (about one business day), which made almost every normal delivery
# early. Now 180 minutes, so normal deliveries sometimes land late and the
# detector's false-positive rate on the happy path is measurable.
PROMISE_PROCESSING_MIN = 360   # PROPOSED. Was 720. Lowered so store delays can make orders late.
PROMISE_BUFFER_MIN = 180

# ---- Step 4b values (PROPOSED unless noted) ----

STORE_DELAY_FACTOR = 3.5
DELAY_TRANSIT_FACTOR = 3.0
RETURN_DELAY_MINUTES = 720
RETURN_SHIPPING_FEE_PCT = 5.00
PAST_DUE_EXTRA_HOURS = 1
REFUND_SETTLE_HOURS = 2
GOODWILL_PCT = 10.0
DAMAGE_PARTIAL_PCT = 50.0
DAMAGE_PARTIAL_PROB = 0.5
POST_DELIVERY_ACCEPT_RATE = 0.10

# ---- Step 4c values (PROPOSED) ----

STORE_DELAY_EXTRA_MIN = 1500
ETA_NOISE_MINUTES = 60
ETA_REVISION_FRACTION =  0.15 # PROPOSED. Was 0.4. Revise the ETA earlier so delays show before the promise.
NEW_ACCOUNT_DAYS = 14
BURST_SIZE = 3
BURST_WINDOW_HOURS = 48

# Store profile shares used by the population script (PROPOSED, match v1 targets).
# Fraud-store collusion scenarios draw only from stores with synthetic_profile == "fraud".
FRAUD_STORE_SHARE = 0.04

SCENARIO_WEIGHTS = {
    "happy_path": 0.883,            # was 0.807; raised so happy share stays ~79% after adding 2%
    "store_delay": 0.03,
    "store_packing_delay": 0.02,    # warning: packing_delay
    "store_dispatch_delay": 0.02,   # warning: dispatch_delay
    "delivery_delay": 0.03,
    "past_due_refund": 0.01,
    "cancel_before_dispatch": 0.02,
    "cancel_abuse": 0.005,
    "cancel_after_dispatch": 0.02,
    "rto_01_refused": 0.01,
    "rto_02_unavailable": 0.01,
    "rto_03_address": 0.01,
    "rto_05_carrier": 0.003,
    "rto_06_store_claim": 0.005,
    "rto_07_lost": 0.002,
    "rf_01_mismatch": 0.01,
    "rf_05_damaged": 0.005,
    "rf_07_goodwill": 0.005,
    "rf_08_post_delivery": 0.01,
    "fraud_ring_phone": 0.004,
    "fraud_cancel_burst": 0.001,
    "fraud_high_value_new": 0.002,
    "fraud_store_collusion": 0.001,
}

# ---- Step 5c values (PROPOSED) ----

# Carrier scan cadence between handover and out-for-delivery, in carrier business
# minutes. Step 4 emitted no scans, which created 15-hour silent gaps on normal
# parcels. Real carriers scan several times a day.
CARRIER_SCAN_INTERVAL_MIN = 360

# ---- Step 5d values (PROPOSED) ----

# Extra store business minutes before packing starts, in store_packing_delay.
# Sized to clearly exceed the 180-minute packing_delay threshold.
PACK_DELAY_EXTRA_MIN = 300