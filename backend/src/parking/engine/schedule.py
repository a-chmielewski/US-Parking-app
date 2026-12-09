"""Expand a rule Schedule into concrete UTC instants within a horizon.

Semantics (documented assumptions, revisit per jurisdiction):
- Windows are local wall-clock in Schedule.time_zone. end <= start crosses midnight;
  00:00–00:00 is a whole day.
- A window belongs to the local date it *starts* on: weekday, effective dates, excluded dates and holidays are
  checked against that date.
- Nonexistent local times (DST spring-forward gap) resolve with fold=0, i.e. shift forward past the gap.
- All comparisons happen in UTC. Python compares/subtracts same-tzinfo datetimes by wall clock,
  which is wrong across DST.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo

from parking.domain.rule import RecurringWindow, Schedule, Weekday

HolidayCalendars = Mapping[str, frozenset[date] | set[date]]

_ALL_DAY = RecurringWindow(days=frozenset(Weekday), start=time(0), end=time(0))


class DateStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    UNCERTAIN = "uncertain"  # e.g. holiday calendar unavailable


@dataclass(frozen=True, slots=True)
class Span:
    """Half-open UTC span [start, end). `certain=False` means activity could not be fully established."""

    start: datetime
    end: datetime
    certain: bool = True


def date_status(schedule: Schedule, day: date, holidays: HolidayCalendars) -> DateStatus:
    if schedule.effective_from is not None and day < schedule.effective_from:
        return DateStatus.INACTIVE
    if schedule.effective_to is not None and day > schedule.effective_to:
        return DateStatus.INACTIVE
    if day in schedule.excluded_dates:
        return DateStatus.INACTIVE
    if schedule.holiday_calendar_id is not None:
        calendar = holidays.get(schedule.holiday_calendar_id)
        if calendar is None:
            return DateStatus.UNCERTAIN
        if day in calendar:
            return DateStatus.INACTIVE
    return DateStatus.ACTIVE


def _local_to_utc(day: date, at: time, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, at, tzinfo=tz).astimezone(UTC)


def expand(
    schedule: Schedule,
    horizon_start: datetime,
    horizon_end: datetime,
    holidays: HolidayCalendars,
) -> tuple[list[Span], list[date]]:
    """Return merged active spans clipped to the horizon, plus the local dates whose status was uncertain."""
    tz = ZoneInfo(schedule.time_zone)
    h_start = horizon_start.astimezone(UTC)
    h_end = horizon_end.astimezone(UTC)
    windows = schedule.windows or [_ALL_DAY]

    raw: list[Span] = []
    uncertain_dates: list[date] = []
    day = h_start.astimezone(tz).date() - timedelta(days=1)  # catch windows that started the previous day
    last = h_end.astimezone(tz).date()
    while day <= last:
        status = date_status(schedule, day, holidays)
        if status is not DateStatus.INACTIVE:
            for w in windows:
                if day.isoweekday() not in w.days:
                    continue
                end_day = day if w.end > w.start else day + timedelta(days=1)
                start = max(_local_to_utc(day, w.start, tz), h_start)
                end = min(_local_to_utc(end_day, w.end, tz), h_end)
                if start < end:
                    raw.append(Span(start, end, certain=status is DateStatus.ACTIVE))
                    if status is DateStatus.UNCERTAIN and day not in uncertain_dates:
                        uncertain_dates.append(day)
        day += timedelta(days=1)
    return merge(raw), uncertain_dates


def merge(spans: list[Span]) -> list[Span]:
    """Merge overlapping/touching spans with the same certainty."""
    out: list[Span] = []
    for s in sorted(spans, key=lambda s: (s.start, s.end)):
        if out and out[-1].certain == s.certain and s.start <= out[-1].end:
            prev = out[-1]
            out[-1] = Span(prev.start, max(prev.end, s.end), prev.certain)
        else:
            out.append(s)
    return out


def subtract(spans: list[Span], holes: list[Span]) -> list[Span]:
    """Remove `holes` from `spans` (used for suspensions)."""
    result = spans
    for h in holes:
        nxt: list[Span] = []
        for s in result:
            if h.end <= s.start or h.start >= s.end:
                nxt.append(s)
                continue
            if s.start < h.start:
                nxt.append(Span(s.start, h.start, s.certain))
            if h.end < s.end:
                nxt.append(Span(h.end, s.end, s.certain))
        result = nxt
    return result
