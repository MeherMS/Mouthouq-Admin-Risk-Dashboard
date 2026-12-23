# Phase 5: Dashboards and Warning Review

**Project:** Deal Lifecycle Risk Detection (Data Team)
**Reference:** technical_roadmap version 2.md, section 8 (Phase 5) and section 6 (timing targets)
**Data:** All synthetic. Generated from seed 2026 on the v1 population (seed 42). Database: lifecycle_v11.db (100,000 deals).
**Status:** Warning pipeline, API, tests, and warnings page complete and verified locally. Demo deployment and internal validation page pending verification (see section 2).

---

## 1. Purpose of this phase

Phase 5 makes the rules detector's output visible and checkable. The roadmap asks for internal views of flagged deals, warning timing, actor response, and outcomes, plus outcome tracking to close the feedback loop.

This phase had five goals:

1. Persist every warning the detector issues, together with its observed outcome, so the dashboard reads stored results rather than rerunning the detector.
2. Expose the warnings through read-only API endpoints that follow the v1 security and response rules.
3. Show warnings, outcomes, and timing on a dashboard page, with every limit stated on the page.
4. Add an internal validation page that compares generator scenarios with the warnings the detector issued.
5. Deploy the demo with the full lifecycle database, so the team can see the warnings page on the hosted site.

Actor response was not built. Each warning records it as "not measured". Measuring it needs a product decision on what counts as a response for each warning type, so it is in the open items.

---

## 2. Status

| Area | Status | Evidence |
|---|---|---|
| Warning persistence | Complete | 34,086 warnings and 34,086 outcomes written, no orphans, no actor responses recorded |
| Query layer | Complete | Smoke check matches the Phase 2 report on precision and median lead for all nine types |
| Warnings API | Complete | Six manual checks passed: summary, list, filter, detail, 404, 401 |
| API tests | Complete | 17 tests in tests/test_warning_api.py pass; full suite passes |
| Warnings dashboard page | Complete | Summary, filtered list, and detail view checked against the API |
| Demo database (LFS) | Pushed, **Pending** Render verification | Local copy checked. Render build and hosted check not yet confirmed |
| Internal validation page | Written, **Pending** local check | Endpoint and page written. Expected-mapping check not yet run |
| Synthetic banner in common.py | Optional, not confirmed | One-line edit to be decided |
| README and non-technical report | Separate phase | Not part of this phase |

---

## 3. What was built

| Component | File | Purpose |
|---|---|---|
| Warning persistence | scripts/persist_warnings.py | Runs the detector on each deal and writes warning and warning_outcome rows. Refuses to run on a non-empty warning table. |
| Query layer | app/lifecycle/warning_queries.py | Summary by type, filtered and paged list, and warning detail with its deal. Reads only warning, outcome, and deal commercial fields. |
| Warnings API | app/api/routers/warning_routes.py | GET /warnings/summary, GET /warnings, GET /warnings/{id} |
| Warnings page | dashboard/pages/6_Warnings.py | Summary table, filtered list, detail view, synthetic-data notice |
| Validation queries | app/lifecycle/validation_queries.py | Scenario counts, expected-warning map, hit rates, any-warning rates |
| Validation API | app/api/routers/validation_routes.py | GET /validation/scenarios (internal) |
| Validation page | dashboard/pages/7_Internal_Validation.py | Scenario table, warnings by scenario, scope note, unmapped-name check |
| Warning tests | tests/test_warning_api.py | Hand-built fixtures with known outcomes; checks values, filters, detail, leakage, and access |
| Demo database | demo_data/risk.db (Git LFS) | Full copy of lifecycle_v11.db, about 350 MB |

Router registration in app/api/main.py: warning_routes and validation_routes were added. No other change to main.py.

---

## 4. Warning pipeline

### 4.1 Persistence

Each deal is loaded with its events, the customer's phone and signup time, and the customer's earlier events. The detector runs on that input, and each warning is stored with its fire time, reason, recipient, and the outcome function's result for the same deal.

The detector never receives scenario labels. The outcome is judged after the fact from the full event history, so it is an observed result, not a generator label.

Recipients (store, customer, carrier, admin) are PROPOSED. They are stored as text and are not yet enforced anywhere.

### 4.2 Results

| Warning type | Fires | Problems observed | Precision | Caught early | Median lead (cal h) | Measured against |
|---|---|---|---|---|---|---|
| delivery_delay | 13,192 | 2,302 | 17.4% | 2,302 | 44.2 | carrier-caused late |
| fraud_signal | 5,032 | 293 | 5.8% | 293 | 232.3 | proxy: refund kept goods |
| refund_anomaly | 3,549 | 302 | 8.5% | 302 | 0.1 | proxy: RF-08 refund paid |
| store_not_accepting | 3,300 | 2,700 | 81.8% | 2,700 | 75.0 | store-caused late |
| delivery_stuck | 2,930 | 1,096 | 37.4% | 1,038 | 25.7 | never attempted |
| rto_risk | 2,727 | 2,727 | 100.0% | 2,727 | 27.0 | returned to store |
| packing_delay | 1,716 | 990 | 57.7% | 990 | 69.4 | store-caused late |
| dispatch_delay | 1,253 | 848 | 67.7% | 845 | 52.0 | store-caused late |
| cancellation_abuse | 387 | 283 | 73.1% | 283 | 0.0 | proxy: pre-dispatch cancel |

These values match the Phase 2 report exactly. The dashboard shows them as stored, with no recomputation.

### 4.3 Reading the table

- **Caught early** is smaller than problems observed for delivery_stuck and dispatch_delay. In those cases the problem happened before the warning fired, so the warning could not have prevented it.
- **Store rules** fire at a fixed offset from a trigger (2 store hours after order, 3 store hours after acceptance, 2 hours before cutoff). Their lead time mostly reproduces that offset. High precision on these rows is a property of how the scenarios were generated, not evidence that the rules work on real stores.
- **Proxy outcomes** (refund anomaly, cancellation abuse, fraud signal) are not observed business outcomes. They are indicative only.
- **delivery_delay** is measured against carrier-caused lateness. Its 17.4% precision reflects that the rule also fires on store-caused lateness, which the carrier outcome counts as false positives. The 44-hour median lead is larger than the roadmap's 24-hour target, but the roadmap targets were not tested with the same definition (see section 8).

---

## 5. Warnings API

All endpoints require the shared API key. Responses contain only warning, outcome, and deal commercial fields.

| Method | Path | Returns |
|---|---|---|
| GET | /warnings/summary | One row per warning type: fires, problems observed, precision, caught early, median lead, outcome label, actor response |
| GET | /warnings | Paged list, newest first. Filters: warning_type, problem_observed. Limit 1 to 200. |
| GET | /warnings/{id} | One warning with its outcome and deal. 404 if missing. |

Every row includes actor_response, set to "not measured". Recall is not returned, because the warning table holds fired warnings only.

Route order: /summary is declared before /{warning_id}, so the word "summary" is not read as an id.

---

## 6. Validation

### 6.1 Purpose

The validation page answers one question: when a scenario happens, does the detector issue the warning we expected? It puts the generator's scenario labels next to the detector's output.

### 6.2 Expected-warning map

Each scenario is mapped to the warning type it is designed to trigger, or to no warning. The map is design intent, not a measured result. It needs product sign-off before anyone treats the hit rates as performance.

Notable mappings:
- past_due_refund and rto_07_lost map to delivery_stuck.
- rto_05_carrier and rto_06_store_claim have no mapped rule. The roadmap defines RTO-05 and RTO-06 types, but no detector rule covers them yet.
- rf_08_post_delivery maps to refund_anomaly. That rule fires only when the customer has an earlier refund request, so a low hit rate for this row is expected and does not indicate a fault.
- fraud_cancel_burst, fraud_high_value_new, and fraud_store_collusion have no mapped rule.

### 6.3 Scenario names

The names in the map are taken from the Phase 1 to 3 document. Any name that does not match the database appears on the page as unmapped. This check exists to catch naming errors, and it has not yet been run against the database.

### 6.4 What the page does not show

- Recall of problems that never received a warning. This is in scripts.phase2_report, which needs the full detector loop.
- Timing against the roadmap section 6 targets.
- Actor response.

---

## 7. Deployment

### 7.1 Database shipping

The full lifecycle database (about 350 MB) is committed to demo_data/risk.db through Git LFS. This is a deliberate choice. A subset would change every summary number and break the link to the Phase 2 results.

The demo database must contain:
- The v1 tables with v2 scores (lr-default-v2-trailing+rules-fraud-v1). Store scores are not built, so store rows are absent and show as Unscored.
- The lifecycle tables.
- The two append-only triggers on event_log.

Before shipping, the file was checked for these tables, triggers, and counts. The local copy was then tested through the API before the commit.

### 7.2 Hosting

| Service | Setting |
|---|---|
| API (Render, free) | DATABASE_URL = sqlite:///./demo_data/risk.db; API_KEY from environment; docs off |
| Dashboard (Streamlit Community Cloud) | API_URL and API_KEY in secrets; not committed |

### 7.3 Costs and limits

- GitHub's free Git LFS plan includes 1 GB of storage and 1 GB of bandwidth per month. The 350 MB file uses about a third of the storage. Bandwidth is the constraint, because each Render build downloads the file.
- Each new version of the database adds about 350 MB to LFS history. Deleting old versions would require rewriting git history, which was not done.

**Pending:** confirm the Render build succeeds, and that the hosted /warnings/summary and the Warnings page show the same numbers as the local copy.

---

## 8. Decisions

| # | Decision | Reason |
|---|---|---|
| 1 | Persist warnings with outcomes at write time | The dashboard reads stored results, so it is fast and matches the Phase 2 report |
| 2 | Store actor_acted as NULL, with actor response shown as "not measured" | Any later event by a store or carrier counts as a response, so the flag would be meaningless |
| 3 | Do not compare measured lead with target_lead_minutes | For store rules, target_lead_minutes is a fire offset from a trigger, not a lead target. Comparing the two would mislead. |
| 4 | Show timing rules as text on the warnings page | Keeps the page honest about what each rule does without implying a pass or fail |
| 5 | Leave recall out of the API and dashboard | Recall needs the detector run on every deal. It stays in the Phase 2 report. |
| 6 | Full database shipped through Git LFS, not a subset | Keeps summary numbers identical to the Phase 2 results |
| 7 | Validation router kept separate from the warnings routes | Validation responses include scenario labels. Keeping them apart limits where the answer key can appear. |
| 8 | Validation page included in the demo, marked internal | Team members need to see how the detector behaves against scenarios, and the page carries its own notice |
| 9 | Shared API key and temporary admin switch inherited, unchanged | Real authentication is still open from Phase 3 |
| 10 | Warnings page filenames use the existing numbering (6 and 7) | Matches the dashboard's page order |
| 11 | Warning reason text checked to contain no scenario names | Reasons are shown on the dashboard, so they must not reveal the answer key |

---

## 9. Testing

| Suite | Coverage | Status |
|---|---|---|
| Warning API tests (17) | Summary values from known warnings, null handling for types without fires, list totals, type and problem filters, combined filters, pagination, detail fields, lead null when the problem came first, 404, no generator fields in JSON or text, 401 with no key or wrong key, health exempt | Passing |
| Full suite (v1 and v2) | Phase 3 API tests and the new warning tests together | Passing |
| Smoke checks | Summary precision and median lead against the Phase 2 report; API checks for summary, list, filter, detail, 404, 401 | Passing |
| Validation endpoint | 23 scenarios, all mapped, expected hit rates | **Pending** |
| Render deployment | Hosted summary and dashboard pages | **Pending** |

The warning tests use hand-built fixtures with fixed outcomes, so they do not depend on the 100,000-deal database. The fixture includes a canary value in synthetic_scenario. If that value ever appears in a response, the leakage test fails.

The dashboard pages were checked by hand. There are still no automated dashboard tests.

---

## 10. Known limits

**Data**
- Every outcome comes from the generator's rules. Results describe the simulator, not real deals.
- Store-rule lead times reproduce the fixed offsets, so they show coverage, not performance.
- Proxy outcomes for refund, cancellation, and fraud rules are indicative only.
- The validation map is design intent and has not been signed off.
- Two fraud scenarios and the RTO-05 and RTO-06 scenarios have no rule, so their rows show no expected warning.

**Measurement**
- Actor response is not measured for any warning.
- Recall is not on the dashboard. It is in the Phase 2 report.
- The timing check against roadmap section 6 uses a different definition for the store rules (fixed offset) than for delivery_delay (promise time). The results are not directly comparable.

**Dashboard**
- The detail selector lists only the warnings on the current page. A direct ID lookup is not included.
- No automated tests for the dashboard pages.

**Platform and security**
- The demo database contains the answer key (synthetic_scenario, is_fraud, default_label). The main API and dashboard never return them, and the validation endpoint returns scenario labels by design. The repo is private and the data is synthetic.
- Each Render build downloads the 350 MB file, so repeated redeploys can use up the monthly LFS bandwidth.
- The shared API key and the temporary admin switch remain. Anyone with the key can call the API, and the admin switch restricts nothing.
- The audit log is not enforced as append-only at the database level (inherited from v1).
- Hosting is in a US region. Acceptable only for synthetic data.
- Compliance (PDPL, SAMA) is out of scope for the prototype.

---

## 11. Open items

**Before the team demo**
- [ ] Verify the Render build and the hosted warnings endpoints and pages (Step 4).
- [ ] Run the validation endpoint check. Confirm all 23 scenario names are mapped.
- [ ] Decide whether to add the synthetic banner line to render_sidebar() in common.py.
- [ ] Write the demo script. It must state that all data is synthetic, scores are for demonstration only, the Admin and Viewer switch is cosmetic, the team shares one key, and the validation page shows the answer key.
- [ ] Product sign-off on the expected-warning map in validation_queries.py.

**After the demo (backlog)**
- [ ] Define the actor-response rule for each warning type, then populate actor_acted.
- [ ] Trigger-based lead-time check for the store rules, so timing is measured against a trigger instead of a fixed offset.
- [ ] Return-leg scans for cancelled-after-dispatch parcels, to reduce the delivery_stuck false fires.
- [ ] Recall on the validation page, using loader.py and the detector loop.
- [ ] Outcome for cancel bursts and a store-side outcome for store collusion.
- [ ] Detail page with a direct warning ID lookup.
- [ ] Automated dashboard tests.
- [ ] Real authentication to replace the shared key and the header identity.
- [ ] Database-level append-only enforcement for audit_log.

**Separate phase**
- README update (in progress).
- Non-technical documentation.

---

## 12. Reference numbers

| Item | Value |
|---|---|
| Customers | 10,000 (healthy 9,215; default-prone 627; fraud actor 158) |
| Stores | 500 (physical categories 282) |
| Lifecycle deals | 100,000 |
| Lifecycle events | about 1,532,865 |
| Warnings | 34,086 (9 types) |
| Warning outcomes | 34,086 (no orphans) |
| Actor responses recorded | 0 |
| Warning API tests | 17 |
| Scenarios in validation map | 23 |
| Demo database | demo_data/risk.db, about 350 MB, Git LFS |