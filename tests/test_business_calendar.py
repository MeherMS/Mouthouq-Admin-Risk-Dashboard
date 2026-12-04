from datetime import date, datetime, timezone

import pytest

from app.lifecycle.business_calendar import (
    RIYADH,
    STORE_SCHEDULE,
    add_business_minutes,
    business_minutes_between,
    dispatch_day_for,
    holiday_name,
    to_riyadh,
)

UTC = timezone.utc


def riyadh(y, m, d, hh, mm) -> datetime:
    """Build a UTC instant from a Riyadh local time."""
    return datetime(y, m, d, hh, mm, tzinfo=RIYADH).astimezone(UTC)


def test_riyadh_is_utc_plus_3():
    assert to_riyadh(datetime(2026, 12, 3, 12, 0, tzinfo=UTC)).hour == 15


def test_naive_datetime_rejected():
    with pytest.raises(ValueError):
        to_riyadh(datetime(2026, 12, 3, 12, 0))


def test_holidays_are_named():
    assert holiday_name(date(2026, 9, 23)) == "National Day"
    assert holiday_name(date(2026, 2, 22)) == "Founding Day"
    assert holiday_name(date(2026, 12, 3)) is None


def test_normal_hours_are_540_minutes():
    # Tuesday 1 Dec 2026, 09:00 to 18:00.
    assert business_minutes_between(
        riyadh(2026, 12, 1, 9, 0), riyadh(2026, 12, 1, 18, 0), STORE_SCHEDULE
    ) == 540


def test_ramadan_hours_are_300_minutes():
    # Tuesday 24 Feb 2026 is in Ramadan (PROPOSED dates): 10:00 to 15:00.
    assert business_minutes_between(
        riyadh(2026, 2, 24, 9, 0), riyadh(2026, 2, 24, 18, 0), STORE_SCHEDULE
    ) == 300


def test_thursday_evening_order_dispatches_sunday():
    # Thursday 3 Dec 2026, 19:00. Past the cutoff. Friday and Saturday are not dispatch days.
    assert dispatch_day_for(riyadh(2026, 12, 3, 19, 0), STORE_SCHEDULE) == date(2026, 12, 6)


def test_order_before_cutoff_dispatches_same_day():
    # Monday 30 Nov 2026, 10:00.
    assert dispatch_day_for(riyadh(2026, 11, 30, 10, 0), STORE_SCHEDULE) == date(2026, 11, 30)


def test_founding_day_moves_dispatch_to_monday():
    # Sunday 22 Feb 2026 is a holiday, so an order at 10:00 dispatches Monday 23 Feb.
    assert dispatch_day_for(riyadh(2026, 2, 22, 10, 0), STORE_SCHEDULE) == date(2026, 2, 23)


def test_eid_closure_moves_dispatch_past_the_holiday():
    # Thursday 19 Mar 2026 at 17:00 is after closing. Fri to Sun are closed (PROPOSED Eid dates).
    assert dispatch_day_for(riyadh(2026, 3, 19, 17, 0), STORE_SCHEDULE) == date(2026, 3, 23)


def test_closed_time_is_skipped_when_counting_minutes():
    # Thu 17:00 to Sun 10:00: Thu 60 + Fri 240 + Sat 240 + Sun 60 = 600.
    assert business_minutes_between(
        riyadh(2026, 12, 3, 17, 0), riyadh(2026, 12, 6, 10, 0), STORE_SCHEDULE
    ) == 600


def test_add_minutes_continues_into_next_day():
    # Thu 17:30 plus 60 open minutes: 30 left on Thursday, then Friday 09:30.
    assert add_business_minutes(riyadh(2026, 12, 3, 17, 30), 60, STORE_SCHEDULE) == riyadh(
        2026, 12, 4, 9, 30
    )


def test_zero_minutes_from_closed_time_returns_next_opening():
    # Thu 20:00 is closed, so the next opening is Friday 09:00.
    assert add_business_minutes(riyadh(2026, 12, 3, 20, 0), 0, STORE_SCHEDULE) == riyadh(
        2026, 12, 4, 9, 0
    )