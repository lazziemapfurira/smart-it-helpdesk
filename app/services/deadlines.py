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

    def state(self, now: datetime) -> str:
        """Return Met, Missed or Overdue, or nothing while there is still time."""
        if self.due_at is None:
            return ""
        if self.done_at:
            return "Met" if self.done_at <= self.due_at else "Missed"
        return "Overdue" if now > self.due_at else ""
