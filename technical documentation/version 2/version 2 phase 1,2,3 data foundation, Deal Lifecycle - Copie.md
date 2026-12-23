# Deal Lifecycle Risk Detection: Phases 1 to 3

**Project:** Deal Lifecycle Risk Detection (Data Team)
**Reference:** `technical_roadmap version 2.md`, sections 1 to 10 and the Phase 0 to 3 definitions
**Data:** All synthetic. No real partner data has been used.
**Metrics source:** `lifecycle_v10.db` (100,000 deals). Sections marked **[refresh from v11]** must be updated from `lifecycle_v11.db` before this document is final.

---

## 1. Status

| Phase | Roadmap requirement | Status |
|---|---|---|
| **1: Data foundation** | Event model, schema, calendar, generator, validation with pass/fail checks, `store_stats`, consistency | **Built and validated (33 of 33 checks pass).** Open: Phase 0 sign-offs, removal of synthetic-only fields before real data, Eid dates for 2026 and 2027. |
| **2: Rules detector v1** | Rules for delivery delay, stuck state, store delays, RTO and refunds. Lead time and precision per warning type. | **Built and measured.** Open: the roadmap's section 6 lead-time targets are not met or not tested for four of nine rules (section 8). |
| **3: Extended scenarios** | Cancellation-fee patterns, fraud signals, shared phone and contact checks | **Built, except contact checks.** Fraud sample is 100,000 deals, but two fraud scenarios are still small. |
| **4: Models** | Baselines first, time-based evaluation | **Not started.** The roadmap says to start only when rules and labels are stable. |

Phases 1 to 3 are closed in code. They are not closed in the roadmap sense, because the open items in section 10 need decisions by people, and real data is needed to test the warnings.

---

## 2. Purpose

These phases build a synthetic lifecycle dataset and a rules detector that flags problems across the deal lifecycle, from order to confirmed delivery. The aim is to show that the pipeline works end to end and that the signals the detector relies on are present in the data before any real data exists. Results describe the generator's rules. They do not show that the warnings work in the market (roadmap section 2).

---

## 3. What was built

| Component | File | Purpose |
|---|---|---|
| Event dictionary | `app/lifecycle/events.py` | 24 event types in 6 stages (roadmap section 4) |
| Lifecycle tables | `app/lifecycle/models.py` | `lifecycle_deals`, `event_log`, `store_stats`, `warning`, `warning_outcome` |
| Business calendar | `app/lifecycle/business_calendar.py` | Store and carrier hours, holidays, Ramadan hours, dispatch days and cutoff |
| Generator config | `app/lifecycle/generator_config.py` | All generator parameters. Values not in Phase 0 are marked PROPOSED. |
| Generator | `app/lifecycle/generator.py` | Builds event timelines per scenario. No database access. |
| Generation script | `scripts/generate_lifecycle.py` | Writes deals and events |
| Store statistics | `app/lifecycle/store_stats.py`, `scripts/build_store_stats.py` | 90-day store statistics and the lifecycle consistency check |
| Loader | `app/lifecycle/loader.py` | Builds detector inputs from the database |
| Rules detector | `app/lifecycle/detector.py` | Nine rules. Sees only information available at each fire time. |
| Evaluation | `app/lifecycle/evaluation.py` | Outcome definitions and metrics |
| Diagnostics | `scripts/diagnose_stuck.py` | Business-time gaps between carrier events |
| Evaluation script | `scripts/evaluate_detector.py` | Prints the metrics table. Writes nothing. |
| Phase 2 report | `scripts/phase2_report.py` | Lead time in calendar and business hours, with the outcome named on every row |
| Persistence | `scripts/persist_warnings.py` | Writes warnings and outcomes to `warning` and `warning_outcome` |
| Validation | `scripts/validate_phase1.py` | 33 pass/fail checks. Exits with code 1 on any failure. |
| Store linkage | `app/synthetic/population.py`, `app/models.py` | Store `synthetic_profile`: legitimate, high_dispute, fraud |

### Migrations

| Revision | Purpose |
|---|---|
| `9a4c2e1b7d10` | Creates the lifecycle tables. SQLite triggers block UPDATE and DELETE on `event_log`. |
| `b7e3d19c4f2a` | Adds `synthetic_profile` to `stores` |
| `c2d8a5f0e913` | Makes `warning_outcome.actor_acted` nullable. NULL means "not measured." |

### Tests

| File | Covers |
|---|---|
| `test_lifecycle_events.py` | Event dictionary completeness |
| `test_business_calendar.py` | Time zone, holidays, Ramadan, business minutes, dispatch days |
| `test_lifecycle_generator.py` | Event sequence, time order, store hours, promise, transit |
| `test_lifecycle_scenarios.py` | Every scenario: ordering, labels, money, RTO, refunds, fraud, ETA revision, packing and dispatch delay, business hours, Ramadan dispatch days, late-rate band |
| `test_detector.py` | Rule behaviour and fire timing |
| `test_evaluation.py` | Outcome definitions and lateness attribution |
| `test_store_stats.py` | Store statistics and consistency check |

All suites passed on the last run.

---

## 4. Decisions

| # | Decision | Basis |
|---|---|---|
| 1 | Table named `lifecycle_deals`, not `deal` | Avoids a clash with the v1 `deals` table |
| 2 | Actors: customer, store, carrier, platform, system | Phase 0 left the list open |
| 3 | `event_log` is append-only, enforced by triggers | Roadmap section 4 |
| 4 | Calendar uses fixed 2026 and 2027 dates, Eid dates PROPOSED | Team decision |
| 5 | Store hours 09:00 to 18:00 Sunday to Thursday, 09:00 to 13:00 Friday and Saturday. Shorter Ramadan hours. | PROPOSED, confirmed by the team |
| 6 | Dispatch Sunday to Thursday, cutoff 16:00 Riyadh time | PROPOSED, confirmed by the team |
| 7 | Carriers use the store schedule | Carrier service days not available |
| 8 | Grace period 24 hours. Cancellation fees 5% before dispatch, 15% after. | PROPOSED, confirmed by the team |
| 9 | Carrier-caused returns keep the 5% return-shipping fee | Team decision |
| 10 | RF-08 rejections recorded as `refund_requested` with `decision: rejected` | Team decision, no new event type |
| 11 | Carrier ETA at handover is a noisy estimate, not the true arrival | Prevents the detector seeing the answer |
| 12 | Carrier scans every 360 carrier business minutes during transit | PROPOSED. Without scans, normal parcels looked stuck. |
| 13 | Promise: processing allowance 360 min, buffer 180 min | PROPOSED, provisional. See section 9. |
| 14 | Store delay adds 1,500 store minutes. Packing delay adds 300. Dispatch delay holds the parcel to the next dispatch day. | PROPOSED. Sized to cross each rule's threshold. |
| 15 | Fraud stores are tagged and used only by the store-collusion scenario | Mirrors v1 |
| 16 | Fraud scenarios total about 0.9% of deals | Roadmap section 5 and team decision |
| 17 | Lateness is attributed to store or carrier using the promise's processing allowance | Design choice, not a measurement |
| 18 | `actor_acted` is NULL for every warning | "Any later event by the actor" is always true for stores and carriers |
| 19 | Lead times reported in calendar hours, with business hours shown alongside | Team decision |
| 20 | `rto_risk` fires on a first refusal or address failure, otherwise on the second failed attempt | Roadmap section 5.2 |
| 21 | Fraud counts kept as generated | Team decision. Small rows marked low-confidence. |
| 22 | Warnings persisted before any false-positive filtering | The dashboard will need them |
| 23 | `delivery_stuck` outcome is "never attempted" (silent parcels only) | Refusals and returns reach the attempt stage, so they are not silent |
| 24 | Contact-sharing check not implemented | Emails are unique by construction. The check could not fire. Team decision. |
| 25 | Fraud sample of 100,000 deals | Team decision, to give fraud rows enough deals |

---

## 5. Data and generator

### 5.1 Population

Customers and stores come from the v1 population, seed 42: 10,000 customers (9,215 healthy, 627 default-prone, 158 fraud actors in 27 shared-phone clusters) and 500 stores (444 legitimate, 36 high-dispute, 20 fraud). The lifecycle generator uses seed 2026.

### 5.2 Scenarios

| Group | Scenario | Weight | Simulates |
|---|---|---|---|
| Normal | `happy_path` | 0.883 | Delivered, some late |
| Store | `store_delay` | 0.03 | Acceptance delayed by 1,500 store minutes |
| Store | `store_packing_delay` | 0.02 | Packing start delayed by 300 store minutes |
| Store | `store_dispatch_delay` | 0.02 | Parcel held to the next dispatch day |
| Carrier | `delivery_delay` | 0.03 | Transit tripled, ETA revised upward |
| Silent | `past_due_refund` | 0.01 | Parcel never moves, refund after promise plus grace |
| Silent | `rto_07_lost` | 0.002 | Lost in transit, returned |
| Cancellation | `cancel_before_dispatch` | 0.02 | Cancelled before dispatch, RF-04 refund |
| Cancellation | `cancel_abuse` | 0.005 | Cancelled just before dispatch to pay the lower fee |
| Cancellation | `cancel_after_dispatch` | 0.02 | Cancelled after handover, returned, RF-03 refund |
| RTO | `rto_01_refused` | 0.01 | Refused at door |
| RTO | `rto_02_unavailable` | 0.01 | Two failed attempts, then returned |
| RTO | `rto_03_address` | 0.01 | Address not found |
| RTO | `rto_05_carrier` | 0.003 | Carrier-caused return |
| RTO | `rto_06_store_claim` | 0.005 | Store marks delivered, carrier fails it |
| Refund | `rf_01_mismatch` | 0.01 | Product mismatch refund |
| Refund | `rf_05_damaged` | 0.005 | Damage refund, full or 50% |
| Refund | `rf_07_goodwill` | 0.005 | 10% goodwill refund |
| Refund | `rf_08_post_delivery` | 0.01 | No-defect refund request, usually rejected |
| Fraud | `fraud_ring_phone` | 0.004 | Shared-phone account keeps goods via RF-08 refund |
| Fraud | `fraud_cancel_burst` | 0.001 | Three cancellations within 48 hours |
| Fraud | `fraud_high_value_new` | 0.002 | High-value order on a new account, RF-01 refund |
| Fraud | `fraud_store_collusion` | 0.001 | Fraud store marks delivered, carrier fails it |

### 5.3 Generation results (100,000 deals)

| Scenario | Deals | Delivered | Late | Late % |
|---|---|---|---|---|
| happy_path | 79,238 | 79,238 | 5,772 | 7.3% |
| store_delay | 2,619 | 2,619 | 2,619 | 100.0% |
| store_packing_delay | 1,716 | 1,716 | 990 | 57.7% |
| store_dispatch_delay | 1,835 | 1,835 | 1,012 | 55.1% |
| delivery_delay | 2,648 | 2,648 | 2,648 | 100.0% |
| rf_01_mismatch | 902 | 902 | 74 | 8.2% |
| rf_05_damaged | 451 | 451 | 44 | 9.8% |
| rf_07_goodwill | 463 | 463 | 38 | 8.2% |
| rf_08_post_delivery | 865 | 865 | 60 | 6.9% |
| fraud_ring_phone | 352 | 352 | 39 | 11.1% |
| fraud_high_value_new | 78 | 78 | 5 | 6.4% |
| Silent, cancellation and RTO scenarios | about 6,900 | 0 | 0 | - |
| fraud_cancel_burst | 239 | 0 | 0 | - |
| fraud_store_collusion | 93 | 0 | 0 | - |

Total: 100,000 deals, 1,532,865 events. 1,787 draws skipped because the customer signed up after the window.

**[refresh from v11]** Paste the v11 generator table here if it differs.

---

## 6. Phase 1 validation

`scripts/validate_phase1.py` runs 33 checks against `lifecycle_v11.db`. Result: **33 of 33 pass**.

| Group | Checks | Result |
|---|---|---|
| Schema | Both append-only triggers present | Pass |
| Integrity | No orphan events, no orphan deals, no nulls in required fields, physical stores only, one `order_created` per deal | Pass |
| Consistency | `lifecycle_deals` agrees with `event_log` on every deal | Pass (0 mismatches on 100,000 deals) |
| Distribution | Customer and store profile shares, happy-path share (79.2%), fraud share (0.8%) | Pass |
| Labels | Happy-path late rate (7.3%, band 3% to 12%); store and delivery delay rates; packing delay rate | Pass |
| Business days | No dispatch on a closed or non-dispatch day; store and carrier events inside their hours | Pass |
| Derived | `store_stats` rows match stores with deals in the window (282 of 282) | Pass |
| Early signal | Each of nine warning types catches at least one problem before its deadline | Pass |

**Note on the early-signal check:** it only requires one caught problem per type. It does not test the section 6 lead-time targets (section 8).

### 6.1 Bugs found by validation and fixed

| Found by | Problem | Fix |
|---|---|---|
| Validation, store and carrier hours | Fixed minute offsets placed events outside opening hours | Offsets now count business minutes |
| Validation, dispatch day | Ramadan close (15:00) is before the 16:00 cutoff, so a late-packed parcel rolled to Friday | Same-day dispatch stays inside today's hours. Regression test sweeps 30 days of Ramadan. |
| Test, delivery delay | ETA revision at 40% of transit came after the promise, so the warning gave no lead | `ETA_REVISION_FRACTION` set to 0.15 (PROPOSED) |

---

## 7. Store statistics

`store_stats` is rebuilt from the event log for a 90-day window ending at the simulation end. It is descriptive only, and the detector never reads it.

- 282 store rows, covering 29,781 deals in the window.
- Fields: median acceptance time, median packing start time (store business minutes), delay rate, RTO rate, refund rate, and store "delivered" claims.
- The consistency check compares `lifecycle_deals` with its events on all 100,000 deals and found no mismatches.

---

## 8. Detector and lead time (Phase 2)

### 8.1 Method

The detector receives only the events available at each fire time, the customer's phone and signup time, and the customer's earlier events. It never receives scenario labels. The scenario label is read only to count happy-path false positives.

Outcomes are observed events, not generator labels. Each row names its outcome. Lead time is the gap from fire time to problem time, in calendar hours and in business hours where the rule has a business clock.

### 8.2 Results (100,000 deals)

**[refresh from v11]** Replace this table with the `phase2_report` output for v11.

| Row | Fires | Precision | Problems | Recall | Lead cal h | Lead bus h | Happy FP |
|---|---|---|---|---|---|---|---|
| store_not_accepting \| store-caused late | 3,300 | 81.8% | 11,592 | 23.3% | 75.0 | 25.0 | 0.7% |
| packing_delay \| store-caused late | 1,716 | 57.7% | 11,592 | 8.5% | 69.4 | 23.1 | 0.0% |
| dispatch_delay \| store-caused late | 1,253 | 67.7% | 11,592 | 7.3% | 52.0 | 22.0 | 0.1% |
| delivery_delay \| any late | 13,192 | 81.5% | 17,896 | 45.1% | 31.0 | 15.3 | 6.6% |
| delivery_delay \| carrier-caused late | 13,192 | 17.4% | 6,304 | 36.5% | 44.2 | 15.1 | 6.6% |
| delivery_stuck \| never attempted | 2,930 | 37.4% | 1,096 | 94.7% | 25.7 | 10.3 | 0.0% |
| rto_risk \| returned to store | 2,727 | 100.0% | 5,512 | 49.5% | 27.0 | - | 0.0% |
| refund_anomaly \| proxy: RF-08 paid | 3,549 | 8.5% | 433 | 69.7% | 0.1 | - | 0.0% |
| cancellation_abuse \| proxy: pre-dispatch cancel | 387 | 73.1% | 2,404 | 11.8% | 0.0 | - | 0.0% |
| fraud_signal \| proxy: refund kept goods | 5,032 | 5.8% | 1,621 | 18.1% | 232.3 | - | 4.7% |

### 8.3 Reading the results

- **rto_risk** is the strongest result: 100% precision with 49.5% recall. Recall is limited by the rule, which fires only on first refusal or address failure, or on the second attempt.
- **store_not_accepting, packing_delay, dispatch_delay** have high precision on the scenarios they target. Recall is low because most store-caused lateness on normal orders is not targeted by any rule. Recall here measures coverage, not performance.
- **delivery_delay** has high precision against any lateness, and low precision against carrier-caused lateness. Its fires on store-caused lateness are correct about the customer's promise but attributed to the store, so they count as false positives under the carrier outcome. The 6.6% happy-path rate comes from the promise baseline.
- **delivery_stuck** has 94.7% recall on silent parcels. Its 37.4% precision is explained in section 8.4.
- **refund_anomaly, cancellation_abuse, fraud_signal** use proxy outcomes, not observed business outcomes. Indicative only.

### 8.4 The delivery_stuck precision gap

All 2,930 fires were checked against the scenario labels. The rule fires on silent parcels correctly. The false fires come from cancel-after-dispatch returns, where the generator writes no scans during the return leg, so the parcel looks silent for about 12 business hours. The outcome excludes cancelled deals, so those fires count as false positives.

Real return-leg tracking would likely reduce these fires. That has not been tested. This is a property of the generator, not a measurement of the rule.

### 8.5 Roadmap section 6 lead-time targets

| Warning | Roadmap target | Status |
|---|---|---|
| `delivery_delay` | Fire 24 business hours before promise | **Not met.** Median lead is about 15 business hours. The gap comes from when carriers reveal delays in the generator, which real data would need to confirm. |
| `store_not_accepting` | Fire at 2 business hours after order | **Not tested this way.** The Phase 2 table measures lead to the late promise, not to the trigger. |
| `packing_delay` | Fire at 3 business hours after acceptance | **Not tested this way.** Same reason. |
| `dispatch_delay` | Fire 2 hours before cutoff | **Not tested this way.** Same reason. |
| `delivery_stuck` | Fire at 12 business hours with no movement | Tested through the silent-parcel outcome. The 12-hour threshold is not tested against real scan cadence. |
| `rto_risk` | Fire right after second failed attempt | Tested. Fires on first refusal and address failure, which the roadmap also marks as detectable early. |
| `refund_anomaly`, `cancellation_abuse`, `fraud_signal` | Fire at request | Tested through proxy outcomes only. |

The store-rule targets need a trigger-based check: the fire time should be the fixed offset from the trigger event, and "met" means the rule fires at that time. This check was not run. Decision pending.

---

## 9. Phase 3: extended scenarios and fraud

### 9.1 What was added

- Cancellation-fee patterns: pre-dispatch cancellation (lower fee) and cancel-abuse timed just before dispatch.
- Repeat-cancellation detection: `cancellation_abuse` looks at earlier cancellations by the same customer in 30 days.
- Fraud scenarios: shared-phone ring, cancellation burst, high-value new-account order, store collusion.
- The `fraud_signal` rule, using a shared phone with earlier accounts.

### 9.2 Results

| Measure | Value | Note |
|---|---|---|
| `cancellation_abuse` precision | 73.1% | Recall 11.8%. The rule needs a prior cancellation, so it misses first-time abuse. |
| `fraud_signal` precision | 5.8% | Proxy outcome. 4.7% happy-path false positives from household phone sharing. |
| `fraud_signal` recall | 18.1% | Proxy outcome |
| Fraud deals | 1,015 of 100,000 (1.0%) | Fraud scenario share, after burst expansion |
| `fraud_cancel_burst` | 239 deals | Measurable count, but no outcome is defined for it |
| `fraud_high_value_new` | 78 deals | Low-confidence |
| `fraud_store_collusion` | 93 deals | Low-confidence. Store-side outcome not measured by any rule. |

### 9.3 Not implemented

- **Contact-sharing check.** Emails are unique by construction in the v1 population, so a shared-email rule cannot fire on this data. Recorded as open, not as a passing check.
- **Outcome for `fraud_cancel_burst`.** No rule in the detector targets bursts of cancellations, so this scenario is generated but not measured.

---

## 10. Open items

### 10.1 Needs a person to decide or provide

| # | Item | Owner |
|---|---|---|
| 1 | Approve or change the timing targets in roadmap section 6 | Product |
| 2 | Confirm the operations taxonomies (RTO and refund types) | Operations |
| 3 | Name owners for the event dictionary and warning rules | Product |
| 4 | Name the person who maintains the holiday calendar each year | Team |
| 5 | Check the 2026 and 2027 Eid dates against official announcements | Team |
| 6 | Confirm or change all PROPOSED values in `generator_config.py` (promise, grace period, fees, scan interval, store delay, scenario weights) | Team |
| 7 | Decide whether to run the trigger-based lead check for store rules (section 8.5) | Team |
| 8 | Decide whether to persist warnings for v11 for the dashboard | Team |

### 10.2 Can be closed in code later

| # | Item |
|---|---|
| 9 | Trigger-based lead-time check for store rules and `dispatch_delay` |
| 10 | Return-leg scans for cancelled-after-dispatch parcels (would reduce the delivery_stuck false fires) |
| 11 | Outcome for `fraud_cancel_burst` |
| 12 | Store-side outcome for `fraud_store_collusion` |
| 13 | Fraud-signal precision improvement (household phone sharing vs fraud rings) |
| 14 | `lifecycle_deals` consistency is checked, but the table is still stored rather than derived. Document as accepted, or derive later. |

### 10.3 Before real data

- Remove synthetic-only fields: `synthetic_scenario` on `lifecycle_deals`, `synthetic_profile` on `customers` and `stores`, and `is_fraud` and `default_label` from v1.
- Re-run every validation check on real data. The thresholds were set for synthetic data and may not apply.
- Replace the shared API key and header-based roles. This is inherited from v1 and remains open.
- Enforce `audit_log` append-only at the database level. Inherited from v1.

---

## 11. Known limits

- **All results come from the generator's rules.** The warnings are tested against assumptions we wrote, not against carrier or store behaviour.
- **Scan cadence (360 minutes) is assumed.** The 12-hour `delivery_stuck` threshold is untested against real scan data.
- **The promise (360-minute processing allowance) is provisional.** It was tuned to give a plausible late rate, not measured. Normal orders are late 7.3% of the time under this setting.
- **Lateness attribution is a design choice.** It is defined in the outcome code and must be stated wherever store and delivery results appear.
- **Proxy outcomes** for refund, cancellation and fraud rules are not observed business outcomes.
- **Fraud counts are small** for two scenarios (78 and 93 deals). Results for those rows are low-confidence.
- **Lead time is calendar hours by default.** Business-hour lead is shown for rules with a business clock.
- **`actor_acted` is not measured** for any warning.
- **Warnings are persisted without false-positive filtering.** The `warning` table includes false positives by design.
- **Eid dates are estimates** until checked.
- **Validation thresholds** were chosen for this synthetic dataset. Passing them shows internal consistency, not realism.

---

## 12. How to reproduce

```powershell
# Tests
python -m pytest tests -v

# Full pipeline into a new database (event_log is append-only)
$env:DATABASE_URL = "sqlite:///./data/lifecycle_v11.db"
alembic upgrade head
python -m scripts.generate_population --full --reset
python -m scripts.generate_lifecycle --deals 100000
python -m scripts.build_store_stats
python -m scripts.evaluate_detector
python -m scripts.phase2_report
python -m scripts.validate_phase1
python -m scripts.persist_warnings
Remove-Item Env:DATABASE_URL
```

Each full regeneration needs a new database file. The generator writes with a fixed seed, so the same code and config give the same data.