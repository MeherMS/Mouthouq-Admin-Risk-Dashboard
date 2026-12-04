"""
Business calendar for the deal lifecycle (roadmap v2, section 3).

Rules:
- Timestamps are stored in UTC. SLAs are evaluated in Asia/Riyadh (UTC+3, no DST).
- Store and carrier clocks use business hours from a Schedule.
- Public holidays close both stores and carriers.
- Ramadan uses shorter hours on all weekdays that normally open.

Values marked PROPOSED are not in Phase 0 and must be confirmed.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

RIYADH = ZoneInfo("Asia/Riyadh")
UTC = timezone.utc

# Guard against an endless loop if a schedule never opens.
_MAX_DAYS = 400

# Python weekday numbers: Monday=0 ... Sunday=6.
SUN, MON, TUE, WED, THU, FRI, SAT = 6, 0, 1, 2, 3, 4, 5
WORK_WEEKDAYS = frozenset({SUN, MON, TUE, WED, THU})   # full days
REDUCED_WEEKDAYS = frozenset({FRI, SAT})               # reduced days


@dataclass(frozen=True)
class DayHours:
    open: time
    close: time


@dataclass(frozen=True)
class Schedule:
    name: str
    hours: dict                 # weekday -> DayHours, or None if closed
    ramadan_hours: dict         # same shape, used during Ramadan
    dispatch_weekdays: frozenset
    dispatch_cutoff: time | None


def _week(full: DayHours, reduced: DayHours) -> dict:
    return {wd: (full if wd in WORK_WEEKDAYS else reduced) for wd in range(7)}


# Public holidays: (first day, last day, name). PROPOSED dates for 2026 and 2027
# are estimates from the lunar calendar and must be checked against official
# Saudi announcements before use.
HOLIDAYS: dict[int, tuple] = {
    2026: (
        (date(2026, 2, 22), date(2026, 2, 22), "Founding Day"),
        (date(2026, 3, 20), date(2026, 3, 22), "Eid al-Fitr"),   # PROPOSED
        (date(2026, 5, 26), date(2026, 5, 29), "Eid al-Adha"),   # PROPOSED
        (date(2026, 9, 23), date(2026, 9, 23), "National Day"),
    ),
    2027: (
        (date(2027, 2, 22), date(2027, 2, 22), "Founding Day"),
        (date(2027, 3, 9), date(2027, 3, 11), "Eid al-Fitr"),    # PROPOSED
        (date(2027, 5, 15), date(2027, 5, 18), "Eid al-Adha"),   # PROPOSED
        (date(2027, 9, 23), date(2027, 9, 23), "National Day"),
    ),
}

# Ramadan: (first day, last day). PROPOSED.
RAMADAN: dict[int, tuple[date, date]] = {
    2026: (date(2026, 2, 18), date(2026, 3, 19)),
    2027: (date(2027, 2, 8), date(2027, 3, 8)),
}


STORE_SCHEDULE = Schedule(
    name="store",
    hours=_week(DayHours(time(9, 0), time(18, 0)), DayHours(time(9, 0), time(13, 0))),
    ramadan_hours=_week(DayHours(time(10, 0), time(15, 0)), DayHours(time(10, 0), time(13, 0))),
    dispatch_weekdays=WORK_WEEKDAYS,
    dispatch_cutoff=time(16, 0),
)

# Carriers do not dispatch, so no cutoff is set. Hours are PROPOSED until
# carrier service days are known.
CARRIER_SCHEDULE = Schedule(
    name="carrier",
    hours=_week(DayHours(time(9, 0), time(18, 0)), DayHours(time(9, 0), time(13, 0))),
    ramadan_hours=_week(DayHours(time(10, 0), time(15, 0)), DayHours(time(10, 0), time(13, 0))),
    dispatch_weekdays=frozenset(),
    dispatch_cutoff=None,
)


def to_riyadh(dt: datetime) -> datetime:
    """Convert an aware datetime to Riyadh local time. Naive input is rejected."""
    if dt.tzinfo is None:
        raise ValueError("naive datetime: attach UTC tzinfo before calling")
    return dt.astimezone(RIYADH)


def holiday_name(d: date) -> str | None:
    for first, last, name in HOLIDAYS.get(d.year, ()):
        if first <= d <= last:
            return name
    return None


def is_ramadan(d: date) -> bool:
    span = RAMADAN.get(d.year)
    return span is not None and span[0] <= d <= span[1]


def open_window(d: date, schedule: Schedule) -> tuple[datetime, datetime] | None:
    """Business hours for one Riyadh local date, or None if closed."""
    if holiday_name(d) is not None:
        return None
    table = schedule.ramadan_hours if is_ramadan(d) else schedule.hours
    hours = table[d.weekday()]
    if hours is None:
        return None
    return (
        datetime.combine(d, hours.open, tzinfo=RIYADH),
        datetime.combine(d, hours.close, tzinfo=RIYADH),
    )


def business_minutes_between(start_utc: datetime, end_utc: datetime, schedule: Schedule) -> float:
    """Minutes the schedule is open between two UTC instants."""
    start = to_riyadh(start_utc)
    end = to_riyadh(end_utc)
    if end <= start:
        return 0.0
    total = 0.0
    d = start.date()
    while d <= end.date():
        window = open_window(d, schedule)
        if window is not None:
            lo = max(window[0], start)
            hi = min(window[1], end)
            if hi > lo:
                total += (hi - lo).total_seconds() / 60
        d += timedelta(days=1)
    return total


def add_business_minutes(start_utc: datetime, minutes: float, schedule: Schedule) -> datetime:
    """
    Return the UTC instant that is `minutes` of open time after start_utc.
    If start_utc is outside opening hours, the count starts at the next opening.
    Passing 0 returns the next opening time (or start_utc if it is already open).
    """
    if minutes < 0:
        raise ValueError("minutes must be >= 0")
    start = to_riyadh(start_utc)
    remaining = minutes
    d = start.date()
    for _ in range(_MAX_DAYS):
        window = open_window(d, schedule)
        if window is not None:
            # On later days, start is earlier than the opening, so max() picks the opening.
            lo = max(window[0], start)
            if lo < window[1]:
                available = (window[1] - lo).total_seconds() / 60
                if remaining <= available:
                    return (lo + timedelta(minutes=remaining)).astimezone(UTC)
                remaining -= available
        d += timedelta(days=1)
    raise RuntimeError("no open time found within the search window")


def dispatch_day_for(order_utc: datetime, schedule: Schedule) -> date:
    """
    The Riyadh local date on which an order is dispatched.
    An order is dispatched the same day only if it arrives before the cutoff
    and before closing. Otherwise it moves to the next dispatch day.
    """
    if schedule.dispatch_cutoff is None:
        raise ValueError(f"schedule '{schedule.name}' has no dispatch cutoff")
    local = to_riyadh(order_utc)
    d = local.date()
    for _ in range(_MAX_DAYS):
        window = open_window(d, schedule)
        if window is not None and d.weekday() in schedule.dispatch_weekdays:
            if d != local.date():
                return d
            if local.time() < schedule.dispatch_cutoff and local < window[1]:
                return d
        d += timedelta(days=1)
    raise RuntimeError("no dispatch day found within the search window")