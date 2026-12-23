# Roadmap: Deal Lifecycle Risk Detection (Data Team)

**Status:** Approved for Phase 0. All data is synthetic until real partner data is available.

---

## 1. Purpose and Scope

The platform is a guarantor between customers and stores. It carries the loss when a deal fails. The data team's job is to detect problems across the full deal lifecycle, from first order to confirmed delivery, early enough for the right actor to act.

**We own:** the event data model, the RTO and refund taxonomy, the business-day calendar, risk rules, anomaly detection, models, warning logic (triggers, recipients, content, timing targets), and internal dashboards.

**We do not own:** notification delivery, the customer, store, or delivery apps, and delivery operations. We do not ship anything. The product team delivers warnings using our rules.

---

## 2. Working Approach

Because no real data exists yet, the sequence is:

1. Define rules, event definitions, and taxonomies.
2. Generate synthetic data for every source.
3. Build the rules detector, then models, then the product layer, on synthetic data.
4. Test each warning against its lead-time target.
5. Switch to real data when it becomes available and re-test.

**Interpretation rule:** passing synthetic tests proves the pipeline works. It does not prove the warnings work in the market. Every synthetic result is labeled as a pipeline test in all reports and dashboards.

---

## 3. Decisions Already Made

| Area | Decision |
|---|---|
| Timezone | Store timestamps in UTC. Evaluate all SLAs in Asia/Riyadh (UTC+3). |
| Clocks | Business hours for store and carrier SLAs. Calendar hours for the platform's internal clock. |
| Working days | Stores use declared working days (default Sunday to Thursday, Friday and Saturday reduced). Carriers use their published service days. |
| Holidays | National Day, Founding Day, Eid al-Fitr, Eid al-Adha, and shorter Ramadan hours. Dates set yearly. |
| RTO taxonomy | Seven types, RTO-01 to RTO-07 (section 5.2). |
| Refund taxonomy | Eight types, RF-01 to RF-08 (section 5.1). |
| Store-side mismatch | Handled by a rule (RTO-06), not a learned target. |
| Fraud | Part of the same detector, not a separate system. |
| Default risk | Removed. The platform does not offer BNPL. |

---

## 4. Event Model

Each deal is a sequence of timestamped events.

| Stage | Events |
|---|---|
| Order | order_created, payment_authorized, payment_failed |
| Store | store_accepted, store_rejected, packing_started, packed, stock_confirmed |
| Dispatch | dispatched, handed_to_carrier |
| Delivery | in_transit, out_for_delivery, delivery_attempted, delivered, delivery_failed |
| Return | returned_to_store, refund_requested, refund_initiated, refund_completed |
| Customer | cancellation_requested, cancelled_before_dispatch, cancelled_after_dispatch, fee_charged, delivery_confirmed |

**Tables:**

- `event_log`: one row per event (deal_id, event_type, actor, occurred_at_utc, source, payload). Append-only.
- `deal`: current summary derived from the log, including promised delivery date, grace period, and fee terms.
- `store_stats`: rolling acceptance time, packing time, delay rate, RTO rate, refund rate, and mismatch count.
- `warning`: every warning issued (deal_id, type, recipient, issued_at_utc, reason, lead-time target, outcome).
- `warning_outcome`: whether the problem happened, when, and whether the actor acted.

---

## 5. Taxonomies

### 5.1 Refund Types

| Code | Name | Trigger | Financial effect (proposed) | Detectable early? |
|---|---|---|---|---|
| RF-01 | Product mismatch | Wrong, missing, or different item | Full refund | Yes, at dispute |
| RF-02 | Past-due shipment | Past promised date plus grace period | Full refund | Yes, before due date |
| RF-03 | Cancelled after dispatch | Cancelled after dispatch, before delivery | Refund minus shipping and handling fee | Yes, at request |
| RF-04 | Cancelled before dispatch | Cancelled before store ships | Refund minus reduced cancellation fee | Yes, at request |
| RF-05 | Damaged on arrival | Damage reported at delivery | Full or partial, by evidence | Partly |
| RF-06 | Failed delivery refund | Returned after failed attempts | Full refund minus return shipping | Yes, after second failed attempt |
| RF-07 | Goodwill partial | Agreed price adjustment | Partial, by policy | Not a risk signal |
| RF-08 | Post-delivery request | Refund requested after confirmed delivery with no defect | Usually rejected; review if frequent | Yes, main abuse pattern |

### 5.2 RTO Types

| Code | Name | Trigger events | Who causes it | Detectable early? |
|---|---|---|---|---|
| RTO-01 | Refused at door | Attempt, refusal, return | Customer | Yes, at refusal |
| RTO-02 | Unavailable after two attempts | Two attempts with no contact, then return | Customer | Yes, after first attempt |
| RTO-03 | Address not found | Failed attempt with address reason, then return | Customer (address data) | Yes, at first attempt |
| RTO-04 | Customer-requested before delivery | Cancelled after dispatch, returned | Customer | Yes, at request |
| RTO-05 | Carrier-caused return | Damage or misrouting | Carrier | Yes |
| RTO-06 | Store-marked delivered, actually returned | Store says delivered, carrier shows return | Store | Yes, at mismatch |
| RTO-07 | Lost in transit, returned | Investigation ends in return | Carrier | Partly |

---

## 6. Timing Targets (Proposed, to Validate on Synthetic Data)

*Target = how far before the problem's deadline the warning must fire.*

| Warning | Trigger | Target | Clock |
|---|---|---|---|
| Store not accepting | No store_accepted within 2 hours of order | Fire at 2 hours | Business hours |
| Packing delay | Accepted, packing not started within 4 hours | Fire at 3 hours | Business hours |
| Dispatch delay | Packed, not dispatched near cutoff | Fire 2 hours before cutoff | Business hours |
| Delivery delay | Expected arrival later than promised date | Fire 24 hours before promise | Business hours (carrier) |
| Delivery stuck | No carrier movement in transit | Fire at 12 hours | Business hours (carrier) |
| RTO risk | Second failed attempt | Fire right after attempt | Calendar hours |
| Refund anomaly | Risky refund pattern | Fire at request | Calendar hours |
| Cancellation abuse | Fee-avoidance pattern | Fire at request | Calendar hours |
| Fraud signal | Shared phone or contact across accounts | Fire at order time | Calendar hours |

**Per-store adjustment:** targets scale with each store's historical performance, so a usually fast store is not held to the same threshold as a slow one.

---

## 7. Synthetic Data Requirements

The generator must produce:

- Full lifecycle timelines with promised dates, grace periods, and delivery attempts.
- All RTO and refund types in section 5, with realistic frequencies.
- Business-day effects: Thursday-night orders processed Sunday, reduced Friday and Saturday capacity, holiday closures.
- Store-side delays, including some false "delivered" claims (RTO-06).
- Cancellations with fee terms, including fee-avoidance patterns.
- Early signals before each problem, so lead time can be measured.

**Acceptance check:** every problem type must have at least one signal that appears before its deadline. If it doesn't, the generator is wrong, not the detector.

---

## 8. Phases

### Phase 0: Definitions (about 1 week)
- Lock sections 3 and 4 as the event dictionary.
- Confirm section 5 taxonomies with operations.
- Set final timing targets with product.
- Tag the current codebase (`v1-bnpl-risk`) before any change.

### Phase 1: Data Foundation
- Event log and derived tables, with migrations. Old tables kept until the new flow works.
- Synthetic generator v2 for the full lifecycle, with Riyadh-time calendar logic.
- Validation: distributions, label rates, business-day checks, and the early-signal check from section 7.

### Phase 2: Rules Detector v1
- Rules for delivery delay, stuck state, store delays, RTO types, and refund types.
- Measure lead time and precision per warning type against its target.

### Phase 3: Extended Scenarios
- Cancellation-fee patterns and fraud signals in the same detector.
- Shared phone and contact checks carried over from the previous version where they still apply.

### Phase 4: Models
- Baselines first (logistic regression), then gradient boosting only if it adds value over the rules.
- Time-based evaluation with a strict cutoff. No future data in features.
- Start only when rules and synthetic labels are stable.

### Phase 5: Dashboards and Warning Review
- Internal views: flagged deals, warning timing, actor response, and outcomes.
- Outcome tracking to close the feedback loop.

### Phase 6: Real-Data Readiness
- Replace synthetic inputs with partner data as agreements are signed.
- Shadow run: detector runs on real events without sending warnings. Compare output with what happened.
- Enable live warnings one type at a time, only after shadow results are reviewed.

---

## 9. Dependencies

| Partner | Needed for | Status |
|---|---|---|
| Delivery companies | Tracking data (highest value) | Not started |
| Salla, Zid | Merchant order and shipment data | Not started |
| SIMAH | Customer credit signals | Not started, long lead time |
| OTP and messaging regulations | Warning channels and timing | Product and compliance to confirm |

Each partner is its own milestone with an owner. None blocks Phases 0 to 3.

---

## 10. Risks

- **Store data can be wrong or manipulated.** Mitigation: cross-check store timestamps against later carrier events.
- **No carrier data until integration.** Delivery warnings will be later than ideal. Mitigation: treat carrier integration as a funded milestone.
- **Synthetic data reflects our assumptions.** Mitigation: label all synthetic results as pipeline tests.
- **Warnings change behavior.** Customers may adjust cancellations once warned. Mitigation: track outcomes against warning exposure.
- **Calendar errors.** Wrong timezone or holiday dates will shift every SLA. Mitigation: unit-test the calendar against known dates.
- **Regulatory limits on messaging** may restrict timing. Mitigation: product and compliance confirm before targets are final.

---

## 11. Open Items

1. Product sign-off on the timing targets in section 6.
2. Operations sign-off on the taxonomies in section 5.
3. Owner for the event dictionary and warning rules on the product side.
4. Who maintains the holiday calendar each year.
5. What store data exists today, even if partial, to shape the store-side generator.

**Recommended first action:** start Phase 0 by locking the event dictionary (section 4), since every later phase depends on it.