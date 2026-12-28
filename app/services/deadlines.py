"""Works out when a ticket is due, counting working hours only.

Working hours are Monday to Friday, 08:00 to 17:00 in Harare, except holidays.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import psycopg

HARARE = ZoneInfo("Africa/Harare")
DAY_STARTS = time(8)
DAY_ENDS = time(17)
SATURDAY = 5  # Python counts Monday as 0


def harare_time(moment: datetime) -> str:
    """Times are stored in UTC and shown in Harare time, such as 2 Mar 2027, 00:31."""
    local = moment.astimezone(HARARE)
    return f"{local.day} {local:%b %Y, %H:%M}"


def add_working_time(start: datetime, amount: timedelta, holidays: set[date]) -> datetime:
    """Return the moment when this much working time has passed since start.

    It walks forward one day at a time, using up each day's working hours.
    """
    now = start.astimezone(HARARE)
    while True:
        opens = datetime.combine(now.date(), DAY_STARTS, HARARE)
        closes = datetime.combine(now.date(), DAY_ENDS, HARARE)
        now = max(now, opens)  # before 08:00, the clock has not started yet

        is_working_day = now.weekday() < SATURDAY and now.date() not in holidays
        if is_working_day and now < closes:
            left_today = closes - now
            if amount <= left_today:
                return (now + amount).astimezone(UTC)
            amount -= left_today

        now = opens + timedelta(days=1)


def working_time_between(start: datetime, end: datetime, holidays: set[date]) -> timedelta:
    """Return how much working time lies between two moments."""
    start, end = start.astimezone(HARARE), end.astimezone(HARARE)
    total = timedelta()
    day = start.date()
    while day <= end.date():
        if day.weekday() < SATURDAY and day not in holidays:
            opens = datetime.combine(day, DAY_STARTS, HARARE)
            closes = datetime.combine(day, DAY_ENDS, HARARE)
            # The part of this working day that lies between start and end, if any.
            total += max(min(end, closes) - max(start, opens), timedelta())
        day += timedelta(days=1)
    return total


def due_after_pause(
    due_at: datetime, paused_at: datetime, resumed_at: datetime, holidays: set[date]
) -> datetime:
    """Return the new due time when a stopped clock starts again.

    The time that was left when it stopped is counted again from now. A
    deadline that had already passed stays as it was: pausing cannot rescue it.
    """
    if due_at <= paused_at:
        return due_at
    time_left = working_time_between(paused_at, due_at, holidays)
    return add_working_time(resumed_at, time_left, holidays)


def load_holidays(connection: psycopg.Connection) -> set[date]:
    return {day for (day,) in connection.execute("SELECT holiday_date FROM holidays").fetchall()}


def work_out_deadlines(
    connection: psycopg.Connection, priority: str, created_at: datetime
) -> tuple[datetime | None, datetime | None]:
    """Return when the first response and the resolution are due.

    Both are empty if the priority has no target, so the ticket can still be saved.
    """
    targets = connection.execute(
        "SELECT response_hours, resolution_hours FROM sla_targets WHERE priority = %s", (priority,)
    ).fetchone()
    if targets is None:
        return None, None

    holidays = load_holidays(connection)
    response_due, resolution_due = (
        add_working_time(created_at, timedelta(hours=hours), holidays) for hours in targets
    )
    return response_due, resolution_due


@dataclass(frozen=True)
class Deadline:
    """One target on one ticket, and whether it has been reached."""

    name: str
    due_at: datetime | None
    done_at: datetime | None
    paused_at: datetime | None = None

    def state(self, now: datetime) -> str:
        """Return Met, Missed, Overdue or Paused, or nothing while there is still time."""
        if self.due_at is None:
            return ""
        if self.done_at:
            return "Met" if self.done_at <= self.due_at else "Missed"
        # A stopped clock is judged by when it stopped, not by the time now.
        if (self.paused_at or now) > self.due_at:
            return "Overdue"
        return "Paused" if self.paused_at else ""
