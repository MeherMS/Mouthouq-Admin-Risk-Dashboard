"""
Tests for the warning endpoints (Step 4).

Uses hand-built warnings with known outcomes, so expected values are fixed
in advance and do not depend on the 100,000-deal dataset.
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.lifecycle.models import (
    DealWarning,
    LifecycleDeal,
    WarningOutcome,
    WarningType,
)

T0 = datetime(2026, 8, 1, 12, 0, tzinfo=timezone.utc)

FORBIDDEN_KEYS = {
    "synthetic_scenario",
    "is_fraud",
    "default_label",
    "synthetic_profile",
    "national_id_hash",
}

WARNING_URLS = ["/warnings/summary", "/warnings"]


@pytest.fixture
def warnings_data(seeded):
    """
    Five warnings on two deals, with known outcomes.

    key      type            problem  problem_at        lead      caught early
    rto_a    rto_risk        yes      T0 + 10 h         10 h      yes
    rto_b    rto_risk        no       none              none      no
    rto_c    rto_risk        yes      T0 - 1 h          none      no (problem came first)
    dd_a     delivery_delay  yes      T0 + 24 h         24 h      yes
    dd_b     delivery_delay  yes      T0 + 48 h         48 h      yes

    The rto deal carries synthetic_scenario="rto_01". It is a canary: if that
    value ever appears in a response, the leakage test fails.
    """
    db = SessionLocal()
    try:
        deal_rto = LifecycleDeal(
            customer_id=seeded["c1"],
            store_id=seeded["s1"],
            amount_sar=Decimal("500"),
            created_at_utc=T0,
            promised_delivery_at_utc=T0 + timedelta(days=3),
            grace_period_hours=24,
            cancel_fee_before_dispatch_pct=Decimal("5"),
            cancel_fee_after_dispatch_pct=Decimal("15"),
            synthetic_scenario="rto_01",
        )
        deal_dd = LifecycleDeal(
            customer_id=seeded["c1"],
            store_id=seeded["s1"],
            amount_sar=Decimal("800"),
            created_at_utc=T0,
            promised_delivery_at_utc=T0 + timedelta(days=3),
            grace_period_hours=24,
            cancel_fee_before_dispatch_pct=Decimal("5"),
            cancel_fee_after_dispatch_pct=Decimal("15"),
            synthetic_scenario="delivery_delay",
        )
        db.add_all([deal_rto, deal_dd])
        db.flush()

        def add(deal, wtype, problem, problem_at):
            w = DealWarning(
                deal_id=deal.id,
                warning_type=wtype,
                recipient="store",
                issued_at_utc=T0,
                reason="test warning",
                target_lead_minutes=None,
            )
            db.add(w)
            db.flush()
            db.add(WarningOutcome(
                warning_id=w.id,
                problem_occurred=problem,
                problem_occurred_at_utc=problem_at,
                actor_acted=None,
                actor_acted_at_utc=None,
            ))
            db.flush()
            return w.id

        ids = {
            "rto_a": add(deal_rto, WarningType.RTO_RISK, True, T0 + timedelta(hours=10)),
            "rto_b": add(deal_rto, WarningType.RTO_RISK, False, None),
            "rto_c": add(deal_rto, WarningType.RTO_RISK, True, T0 - timedelta(hours=1)),
            "dd_a": add(deal_dd, WarningType.DELIVERY_DELAY, True, T0 + timedelta(hours=24)),
            "dd_b": add(deal_dd, WarningType.DELIVERY_DELAY, True, T0 + timedelta(hours=48)),
        }
        db.commit()
        return ids
    finally:
        db.close()


@pytest.fixture
def anon_client(seeded):
    """Client with no API key, for testing the 401 path."""
    from app.api.main import app
    return TestClient(app)


def _all_keys(obj):
    """Yield every dict key found anywhere in a nested JSON structure."""
    if isinstance(obj, dict):
        for key, value in obj.items():
            yield key
            yield from _all_keys(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from _all_keys(value)


# ---------- Summary ----------

def test_summary_has_one_row_per_warning_type(client, warnings_data):
    r = client.get("/warnings/summary")
    assert r.status_code == 200
    rows = {row["warning_type"]: row for row in r.json()}
    assert set(rows) == {wt.value for wt in WarningType}


def test_summary_values_match_known_warnings(client, warnings_data):
    rows = {row["warning_type"]: row for row in client.get("/warnings/summary").json()}

    rto = rows["rto_risk"]
    assert rto["fires"] == 3
    assert rto["problem_observed"] == 2
    assert rto["precision"] == pytest.approx(2 / 3)
    assert rto["caught_early"] == 1
    assert rto["median_lead_hours"] == pytest.approx(10.0)

    dd = rows["delivery_delay"]
    assert dd["fires"] == 2
    assert dd["problem_observed"] == 2
    assert dd["precision"] == pytest.approx(1.0)
    assert dd["caught_early"] == 2
    assert dd["median_lead_hours"] == pytest.approx(36.0)


def test_summary_types_without_fires_have_null_values(client, warnings_data):
    rows = {row["warning_type"]: row for row in client.get("/warnings/summary").json()}
    fraud = rows["fraud_signal"]
    assert fraud["fires"] == 0
    assert fraud["precision"] is None
    assert fraud["median_lead_hours"] is None


def test_summary_marks_actor_response_not_measured(client, warnings_data):
    for row in client.get("/warnings/summary").json():
        assert row["actor_response"] == "not measured"


# ---------- List ----------

def test_list_total_without_filters(client, warnings_data):
    body = client.get("/warnings").json()
    assert body["total"] == 5
    assert len(body["items"]) == 5


def test_list_filter_by_type(client, warnings_data):
    body = client.get("/warnings", params={"warning_type": "rto_risk"}).json()
    assert body["total"] == 3
    assert all(item["warning_type"] == "rto_risk" for item in body["items"])


def test_list_filter_by_problem_observed(client, warnings_data):
    yes = client.get("/warnings", params={"problem_observed": "true"}).json()
    no = client.get("/warnings", params={"problem_observed": "false"}).json()
    assert yes["total"] == 4
    assert no["total"] == 1
    assert no["items"][0]["id"] == warnings_data["rto_b"]


def test_list_combined_filters(client, warnings_data):
    body = client.get(
        "/warnings",
        params={"warning_type": "rto_risk", "problem_observed": "false"},
    ).json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == warnings_data["rto_b"]


def test_list_pagination(client, warnings_data):
    first = client.get("/warnings", params={"limit": 2, "offset": 0}).json()
    last = client.get("/warnings", params={"limit": 2, "offset": 4}).json()
    assert first["total"] == 5
    assert len(first["items"]) == 2
    assert len(last["items"]) == 1


# ---------- Detail ----------

def test_detail_returns_warning_outcome_and_deal(client, warnings_data, seeded):
    r = client.get(f"/warnings/{warnings_data['rto_a']}")
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == warnings_data["rto_a"]
    assert body["problem_observed"] is True
    assert body["lead_hours"] == pytest.approx(10.0)
    assert body["actor_response"] == "not measured"
    assert body["deal"]["customer_id"] == seeded["c1"]
    assert body["deal"]["amount_sar"] == pytest.approx(500.0)


def test_detail_lead_is_null_when_problem_came_first(client, warnings_data):
    body = client.get(f"/warnings/{warnings_data['rto_c']}").json()
    assert body["problem_observed"] is True
    assert body["lead_hours"] is None


def test_detail_missing_id_returns_404(client, warnings_data):
    r = client.get("/warnings/999999")
    assert r.status_code == 404


# ---------- No answer-key fields ----------

def test_responses_contain_no_generator_fields(client, warnings_data):
    urls = WARNING_URLS + [f"/warnings/{warnings_data['rto_a']}"]
    for url in urls:
        r = client.get(url)
        assert r.status_code == 200, url
        keys = set(_all_keys(r.json()))
        assert not (keys & FORBIDDEN_KEYS), f"{url} leaked {keys & FORBIDDEN_KEYS}"


def test_scenario_value_does_not_appear_in_text(client, warnings_data):
    for url in WARNING_URLS + [f"/warnings/{warnings_data['rto_a']}"]:
        assert "rto_01" not in client.get(url).text, url
        assert "delivery_delay_scenario" not in client.get(url).text, url


# ---------- Access control ----------

def test_no_key_returns_401(anon_client, warnings_data):
    for url in WARNING_URLS:
        assert anon_client.get(url).status_code == 401, url


def test_wrong_key_returns_401(anon_client, warnings_data):
    r = anon_client.get("/warnings/summary", headers={"X-API-Key": "wrong-key"})
    assert r.status_code == 401


def test_health_needs_no_key(anon_client, seeded):
    assert anon_client.get("/health").status_code == 200