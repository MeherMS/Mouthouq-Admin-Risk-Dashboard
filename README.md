# Deal Lifecycle Risk Platform

A prototype for a Saudi payment platform that acts as a guarantor between customers and stores. It has two parts:

- **Part A: Admin Risk Dashboard (version 1).** A dashboard that shows customers and stores with fraud risk, records admin actions, and shows observed delivery history for physical-goods orders.
- **Part B: Deal Lifecycle Risk Detection (version 2).** A rules detector that follows each deal from order to confirmed delivery and warns the right actor early enough to act.

> **Prototype status:** All data is synthetic. Scores, warnings, and metrics describe the data generator's rules, not real customers or stores. Do not use any output for real decisions.

---

## Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Part A: Admin Risk Dashboard](#part-a-admin-risk-dashboard)
- [Part B: Deal Lifecycle Risk Detection](#part-b-deal-lifecycle-risk-detection)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Configuration](#configuration)
- [Running Tests](#running-tests)
- [API Overview](#api-overview)
- [Known Limits](#known-limits)
- [Documentation](#documentation)
- [Roadmap](#roadmap)
- [License and Contact](#license-and-contact)

---

## Overview

The platform needs to detect two kinds of problems:

| Problem | Meaning | Where it is handled |
|---|---|---|
| **Fraud risk** | The customer intends to defraud the platform from the start | Part A (dashboard) and Part B (fraud signals) |
| **Deal failure** | A deal goes wrong during fulfilment: late delivery, return to origin (RTO), refund, or cancellation | Part B (rules detector) |

Default risk (customers who want to pay but cannot) is **not** part of this project. The platform does not offer buy-now-pay-later (BNPL) products, so default scoring was removed.

---

## Architecture

```
Synthetic data generator
(customers, stores, deals, payments, shipments, lifecycle events)
        │
        ├────────────────────────────────────────────┐
        ▼                                            ▼
Part A: scoring (scripts/run_scoring.py)     Part B: lifecycle generator
├─ Fraud: rule-based                         (app/lifecycle/)
└─ Shipment history: observed, not learned          │
        │                                            ▼
        ▼                                   event_log (append-only)
 risk_scores table                          lifecycle_deals, store_stats
        │                                            │
        ▼                                            ▼
 SQLite (SQLAlchemy / Alembic)              Rules detector (app/lifecycle/detector.py)
        │                                            │
        ▼                                            ▼
 FastAPI backend  ◄── X-API-Key, X-Admin-Id   warning, warning_outcome tables
        │
        ▼
 Streamlit dashboard (calls the API only)
```

- **Database:** SQLite for the prototype, behind SQLAlchemy so that moving to PostgreSQL is a configuration change.
- **Backend:** FastAPI. It is the only layer the dashboard talks to.
- **Dashboard:** Streamlit. It never reads the database directly.
- **Detector (Part B):** runs in batch on synthetic data. It is not yet connected to the dashboard.

---

## Part A: Admin Risk Dashboard

### Features

- **Fraud risk per customer:** transparent rules, with points and bands.
- **Overview:** risk band counts, a trend of high-risk entities, and separate top-10 lists for fraud.
- **Customer and store profiles:** fraud score, score history, rule explanations, transactions, deals, and shipment history.
- **Shipment history:** observed delivery performance for each customer's physical-goods orders, including first-attempt success rate, on-time rate, store-marked returns, and failure reasons.
- **Admin actions:** freeze or unfreeze customers, approve or reject stores, flag for review, and add notes. Every action requires a reason of at least three characters and is written to an audit trail.
- **Action log:** a filterable record of who did what and when.

### Fraud risk

Fraud is scored with transparent rules, not a learned model.

| Rule | Points |
|---|---|
| Phone number shared with another account | 60 |
| Two or more cancelled deals in the last 90 days | 40 |

Scores are capped at 100. Bands: **Low** 0 to 39, **Medium** 40 to 69, **High** 70 to 100.

Earlier fraud signals (rapid purchase activity and disputes) showed no useful effect on the training data and are not used.

### Shipment and delivery outputs

The team planned four delivery-related outputs. Each was tested against the synthetic data.

| Output | What the dashboard shows | Status |
|---|---|---|
| **Delivery success** | Observed first-attempt success rate per customer, with sample size | Learned model not adopted: it could not separate customer groups |
| **RTO (return to origin)** | Rule-based monitor counting store-marked deliveries that were later returned | No model: only 34 ordinary returns exist, too few to learn from |
| **ETA (expected delivery days)** | Route estimate (median actual time per city pair) next to the promised date | Route estimate only: error 0.64 days vs 0.65 days for the promised date |
| **Failure reason** | Observed mix of failure reasons per customer | Learned model not adopted: 69.2% accuracy equals always guessing the most common reason |

**Scope of the shipment data**
- Shipments exist only for physical-goods stores: electronics, furniture, fashion, and automotive (282 of 500 stores).
- Distances between the six cities are hand-written approximations, not measured.
- Store-marked returns come from a generator rule, not observed behavior.

### Dashboard pages

1. **Overview:** counts by band, fraud trend, top 10 by fraud score.
2. **Customers:** searchable list, filters, and profile with actions, notes, history, transactions, and shipments.
3. **Stores:** searchable list and profile with dispute and refund figures. Store risk scores are not built yet, so stores show as **Unscored**.
4. **Action log:** read-only record of all actions and notes.

Each action shows a confirmation step with the reason before it is sent. Viewers can read everything but cannot change records.

### Part A data (synthetic)

| Item | Count |
|---|---|
| Customers | 10,000 (healthy 9,215; default-prone 627; fraud actor 158) |
| Stores | 500 (legitimate 444; high-dispute 36; fraud 20) |
| Deals | 152,607 |
| Transactions | 221,585 |
| Payment events | 225,653 |
| Fraud deals | 874 |
| Shipments | 80,380 (delivered 79,914; RTO 466) |

Fraud bands: 9,379 Low, 601 Medium, 20 High.

---

## Part B: Deal Lifecycle Risk Detection

### Scope

**We own:** the event data model, the RTO and refund taxonomies, the business-day calendar, risk rules, anomaly detection, models, warning logic, and internal dashboards.

**We do not own:** notification delivery, the customer, store, or delivery apps, and delivery operations. The product team delivers warnings using our rules.

### Time and calendar decisions

| Area | Decision |
|---|---|
| Timestamps | Stored in UTC. All SLAs evaluated in Asia/Riyadh (UTC+3). |
| Store hours | 09:00 to 18:00 Sunday to Thursday; 09:00 to 13:00 Friday and Saturday; shorter Ramadan hours |
| Dispatch | Sunday to Thursday, cutoff 16:00 Riyadh time |
| Holidays | National Day, Founding Day, Eid al-Fitr, Eid al-Adha. Dates set yearly. Eid dates for 2026 and 2027 are estimates until checked. |
| Carriers | Use the store schedule (carrier service days not yet available) |

### Event model

Each deal is a sequence of timestamped events, grouped by stage:

| Stage | Events |
|---|---|
| Order | order_created, payment_authorized, payment_failed |
| Store | store_accepted, store_rejected, packing_started, packed, stock_confirmed |
| Dispatch | dispatched, handed_to_carrier |
| Delivery | in_transit, out_for_delivery, delivery_attempted, delivered, delivery_failed |
| Return | returned_to_store, refund_requested, refund_initiated, refund_completed |
| Customer | cancellation_requested, cancelled_before_dispatch, cancelled_after_dispatch, fee_charged, delivery_confirmed |

**Tables:** `event_log` (append-only, enforced by database triggers), `lifecycle_deals`, `store_stats`, `warning`, `warning_outcome`.

### Taxonomies

**Refund types (RF-01 to RF-08):** product mismatch, past-due shipment, cancelled after dispatch, cancelled before dispatch, damaged on arrival, failed delivery, goodwill partial, post-delivery request.

**RTO types (RTO-01 to RTO-07):** refused at door, unavailable after two attempts, address not found, customer-requested before delivery, carrier-caused, store-marked delivered but actually returned, lost in transit and returned.

### Rules detector (nine rules)

| Rule | Warns about |
|---|---|
| `store_not_accepting` | Store has not accepted the order in time |
| `packing_delay` | Accepted order not packed in time |
| `dispatch_delay` | Packed order missed the dispatch cutoff |
| `delivery_delay` | Expected arrival is later than the promise |
| `delivery_stuck` | No carrier movement for too long |
| `rto_risk` | Refusal, address failure, or second failed attempt |
| `refund_anomaly` | Risky refund pattern (proxy: RF-08 paid) |
| `cancellation_abuse` | Fee-avoidance pattern (proxy: pre-dispatch cancel after earlier cancellations) |
| `fraud_signal` | Shared phone with earlier accounts (proxy: refund kept goods) |

The detector sees only events available at each fire time. It never reads scenario labels.

### Results snapshot (100,000 deals, lifecycle_v10)

These metrics come from `lifecycle_v10.db`. A refresh on `lifecycle_v11.db` is pending.

| Rule and outcome | Fires | Precision | Recall | Lead time (calendar h) |
|---|---|---|---|---|
| `store_not_accepting` vs store-caused late | 3,300 | 81.8% | 23.3% | 75.0 |
| `packing_delay` vs store-caused late | 1,716 | 57.7% | 8.5% | 69.4 |
| `dispatch_delay` vs store-caused late | 1,253 | 67.7% | 7.3% | 52.0 |
| `delivery_delay` vs any late | 13,192 | 81.5% | 45.1% | 31.0 |
| `delivery_stuck` vs never attempted | 2,930 | 37.4% | 94.7% | 25.7 |
| `rto_risk` vs returned to store | 2,727 | 100.0% | 49.5% | 27.0 |
| `cancellation_abuse` (proxy) | 387 | 73.1% | 11.8% | 0.0 |
| `fraud_signal` (proxy) | 5,032 | 5.8% | 18.1% | 232.3 |

**How to read this table**
- Recall on store rules measures coverage of the scenarios each rule targets, not overall performance.
- `delivery_delay` has low precision against carrier-caused lateness, because fires on store-caused lateness count as false positives under that outcome.
- `delivery_stuck` false fires come from cancel-after-dispatch returns, where the generator writes no scans during the return leg.
- Refund, cancellation, and fraud rules use proxy outcomes. Their results are indicative only.

### Phase status

| Phase | Status |
|---|---|
| 0: Definitions | Approved. Sign-offs for timing targets and taxonomies still open. |
| 1: Data foundation | Built and validated: 33 of 33 checks pass (on v11). |
| 2: Rules detector v1 | Built and measured. Four of nine store and carrier targets not tested the way the roadmap specifies. |
| 3: Extended scenarios | Built, except the contact-sharing check (emails are unique by construction, so it cannot fire). |
| 4: Models | Learned lateness models tested and not adopted. The rules detector is the deliverable. |
| 5: Dashboards and warning review | Not started |
| 6: Real-data readiness | Not started. Waiting for partner data. |

### Phase 4 finding

Learned late-delivery models were tested with a time-based split. The strong-looking handover result (AUC 0.77, precision 0.955 at top 2%) is explained by the generator's promise formula and transit rule, not by handling behavior. Early-stage models show only a weak signal, also from route length. Learned lateness models should not be used until real carrier and store data is available.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.11+ |
| Database | SQLite (PostgreSQL later) |
| ORM and migrations | SQLAlchemy 2.x, Alembic |
| Synthetic data | Faker, NumPy, pandas |
| ML | scikit-learn (logistic regression, used for the lifecycle checks) |
| API | FastAPI, Pydantic |
| Dashboard | Streamlit, Plotly |
| Testing | pytest |
| Hosting (demo) | Render (API), Streamlit Community Cloud (dashboard) |

---

## Project Structure

```
app/
  api/                FastAPI application, routers, schemas, auth
  synthetic/          Part A synthetic generator (population, history)
  lifecycle/          Part B lifecycle model
    events.py         Event dictionary (24 event types)
    models.py         Lifecycle tables
    business_calendar.py
    generator_config.py
    generator.py
    loader.py
    detector.py       Nine rules
    evaluation.py     Outcome definitions and metrics
    store_stats.py
    checkpoints.py    Phase 4 checkpoint dataset
    baseline.py       Phase 4 baselines and split
dashboard/            Streamlit application
scripts/              Generation, scoring, evaluation, validation, reports
alembic/              Database migrations
tests/                API, feature, calendar, generator, detector, and evaluation tests
notebooks/            Part A data validation
demo_data/            Seeded demo database (Git LFS)
```

---

## Getting Started

### Prerequisites
- Python 3.11+
- Git LFS (for the demo database)

### Setup

```bash
git clone <repo-url>
cd Mouthouq-Admin-Risk-Dashboard
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Part A: run the dashboard locally

```bash
# 1. Apply database migrations
alembic upgrade head

# 2. Seed users and compute scores
python -m scripts.seed_users
python scripts/run_scoring.py

# 3. Start the API
uvicorn app.api.main:app --reload

# 4. Start the dashboard (second terminal)
streamlit run dashboard/app.py
```

### Part B: build the lifecycle dataset and run the detector

Use a new database file for each full regeneration, because `event_log` is append-only.

```bash
export DATABASE_URL="sqlite:///./data/lifecycle_v11.db"

alembic upgrade head
python -m scripts.generate_population --full --reset
python -m scripts.generate_lifecycle --deals 100000
python -m scripts.build_store_stats
python -m scripts.evaluate_detector
python -m scripts.phase2_report
python -m scripts.validate_phase1
python -m scripts.persist_warnings

unset DATABASE_URL
```

Phase 4 checks (optional):

```bash
python -m scripts.build_checkpoints
python -m scripts.run_baseline
python -m scripts.check_single_feature
python -m scripts.check_stability
python -m scripts.compare_rules
python -m scripts.check_handover_buckets
python -m scripts.check_within_buckets
python -m scripts.check_promise_window
```

The generators use fixed seeds, so the same code and configuration produce the same data.

---

## Configuration

| Variable | Used by | Purpose |
|---|---|---|
| `DATABASE_URL` | API, scripts | Database connection string |
| `API_KEY` | API, dashboard | Shared key required on every request except health checks |
| `API_URL` | Dashboard | Address of the API |

Keep real keys out of the repository. Use environment variables locally and Streamlit secrets in the hosted dashboard. The generator's PROPOSED values (promise, grace period, fees, scan interval, store delay, scenario weights) live in `app/lifecycle/generator_config.py` and need team confirmation.

---

## Running Tests

```bash
python -m pytest tests -v
```

The lifecycle tests cover the event dictionary, business calendar (including Ramadan dispatch days), generator behavior, every scenario, detector rules and fire timing, evaluation definitions, and store statistics. The dashboard has no automated tests and was checked by hand.

---

## API Overview

| Area | Examples |
|---|---|
| Health | `GET /health`, `GET /health/db` |
| Read | `GET /customers`, `GET /customers/{id}`, `GET /stores`, `GET /stores/{id}` |
| Shipments | `GET /customers/{id}/shipments/summary` |
| Dashboard | `GET /dashboard/summary`, `GET /scores/history/{type}/{id}` |
| Transactions | `GET /customers/{id}/transactions`, `GET /stores/{id}/transactions` |
| Actions (admin) | `POST /customers/{id}/freeze`, `POST /stores/{id}/approve`, `POST /{type}/{id}/flag-review`, `POST /{type}/{id}/notes` |
| Audit | `GET /actions` |

Interactive API docs are off by default.

---

## Known Limits

**Data**
- All labels and patterns come from the generator's rules. Results describe the simulation, not real customers or stores.
- Carrier scan cadence (360 minutes) and the 12-hour stuck threshold are assumed, not measured.
- Shipment distances are hand-written approximations.
- Store-marked returns are a generator rule.
- Fraud is rare (158 customers, 874 deals). Two lifecycle fraud scenarios have fewer than 100 deals and are low-confidence.
- Proxy outcomes (refund, cancellation, fraud) are not observed business outcomes.
- Lateness attribution (store vs carrier) is a design choice, not a measurement.
- The simulation starts in November 2025 (warm-up) and ends 15 November 2026. Deals and shipments near the end are incomplete.

**Models and rules**
- The fraud model is two rules, not a learned model.
- Delivery success, failure reason, and RTO are not predictive. ETA is a route estimate.
- Learned lateness models were not adopted. Their handover signal comes from the generator's promise and transit rules.
- Test results were checked on the same cutoff several times, so they confirm the design rather than providing an independent test.
- Validation thresholds were chosen for synthetic data. Passing them shows internal consistency, not realism.
- The `delivery_stuck` precision gap comes from missing return-leg scans in the generator.

**Platform and security**
- Admin identity is an unverified header. The Admin and Viewer switch does not restrict anything.
- A single shared API key is used. It cannot identify individual users.
- Demo hosting is ephemeral: admin actions and notes reset when the hosted API restarts.
- The audit log is not enforced as append-only at the database level (Part A). Part B's `event_log` uses triggers.
- No automated dashboard tests.
- Store risk scores are not built.
- Hosting is in a US region, acceptable only for synthetic data.
- No compliance review. PDPL and SAMA requirements must be addressed before any real use.
- The contact-sharing check is not implemented.

---

## Documentation

| Document | Covers |
|---|---|
| `technical_roadmap.md` | Original Part A roadmap (version 1) |
| `technical_roadmap version 2.md` | Part B roadmap, approved for Phase 0 |
| `Synthetic Data Foundation.md` | Part A Phase 1: schema and generator |
| `phase2 Model.md` | Part A Phase 1 and 2 summary |
| `Phase 3 Backend API (FastAPI).md` | Part A API |
| `Phase 4 dashboard (streamlit).md` | Part A dashboard |
| `Phase 5 Demo Deployment.md` | Part A demo deployment |
| `phase 6 full upgrade (add models).md` | Part A shipments and default model rewrite (default model later removed from scope) |
| `Admin Risk Dashboard Project non technical Report.md` | Non-technical project report |
| `version 2 phase 0 Definitions and Decisions.md` | Part B Phase 0 definitions |
| `version 2 phase 1,2,3 data foundation, Deal Lifecycle.md` | Part B Phases 1 to 3 |
| `version 2 phase 4 models.md` | Part B Phase 4 checkpoint models |

---

## Roadmap

**Part A**
- Batch scoring job that writes versioned scores and top factors
- SHAP-style factor chart after the scoring job
- Real authentication to replace the header identity and shared key
- Database-level append-only enforcement for `audit_log`
- Store risk scores
- Log rejected action attempts (403, 404, 409)
- Dashboard tests

**Part B**
- Refresh all metrics on `lifecycle_v11.db`
- Trigger-based lead-time check for store rules
- Return-leg scans for cancelled-after-dispatch parcels
- Store-side outcome for store-collusion fraud
- Deal-level bootstrap for Phase 4 gaps
- Dashboard views for flagged deals, warning timing, and outcomes (Phase 5)
- Partner data integration and shadow run (Phase 6)

**Shared**
- Migration to PostgreSQL and a managed host
- Compliance review (PDPL, SAMA)

---

## License

Not specified. This is a private project.

## Contact

Meher Selmi: selmi.ms1995@gmail.com
```