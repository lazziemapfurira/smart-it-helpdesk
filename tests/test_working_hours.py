"""Deadlines count working hours only. These tests need no database."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.services.deadlines import (
    HARARE,
    Deadline,
    add_working_time,
    due_after_pause,
    working_time_between,
)

GOOD_FRIDAY, EASTER_MONDAY = date(2027, 3, 26), date(2027, 3, 29)
HOLIDAYS = {GOOD_FRIDAY, EASTER_MONDAY}


def harare(text):
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=HARARE)


# 5 March 2027 is an ordinary Friday.
@pytest.mark.parametrize(
    ("logged", "hours", "due"),
    [
        # The roadmap's example: a P2 logged on Friday at 16:30.
        ("2027-03-05 16:30", 2, "2027-03-08 09:30"),
        ("2027-03-05 16:30", 9, "2027-03-08 16:30"),
        # Within one day, and finishing exactly as the day ends.
        ("2027-03-03 09:15", 4, "2027-03-03 13:15"),
        ("2027-03-03 08:00", 9, "2027-03-03 17:00"),
        # Logged outside working hours, so the clock starts at the next 08:00.
        ("2027-03-03 06:00", 1, "2027-03-03 09:00"),
        ("2027-03-03 17:00", 1, "2027-03-04 09:00"),
        ("2027-03-03 23:30", 1, "2027-03-04 09:00"),
        ("2027-03-06 11:00", 1, "2027-03-08 09:00"),  # Saturday
        ("2027-03-07 23:00", 1, "2027-03-08 09:00"),  # Sunday
        # P3 and P4 resolution: three and five full working days.
        ("2027-03-04 10:00", 27, "2027-03-09 10:00"),
        ("2027-03-04 10:00", 45, "2027-03-11 10:00"),
        # Over Easter, which removes a Friday and a Monday.
        ("2027-03-25 16:00", 2, "2027-03-30 09:00"),
        ("2027-03-26 10:00", 1, "2027-03-30 09:00"),  # logged on the holiday itself
    ],
)
def test_due_time(logged, hours, due):
    assert add_working_time(harare(logged), timedelta(hours=hours), HOLIDAYS) == harare(due)


def test_result_is_in_utc_whatever_the_start_uses():
    in_harare = harare("2027-03-05 16:30")

    results = [
        add_working_time(start, timedelta(hours=2), set())
        for start in (in_harare, in_harare.astimezone(UTC))
    ]

    assert results[0] == results[1] == datetime(2027, 3, 8, 7, 30, tzinfo=UTC)
    assert all(result.tzinfo is UTC for result in results)


def test_matches_counting_every_minute_by_hand():
    """A slow, simple second method. If both agree, neither is likely to be wrong."""

    def count_minutes(start, minutes):
        moment = start
        while minutes:
            if moment.weekday() < 5 and moment.date() not in HOLIDAYS and 8 <= moment.hour < 17:
                minutes -= 1
            moment += timedelta(minutes=1)
        return moment

    for step in range(12):
        start = harare("2027-03-24 07:50") + timedelta(hours=11 * step, minutes=7 * step)
        for hours in (1, 9, 27):
            expected = count_minutes(start, hours * 60)
            assert add_working_time(start, timedelta(hours=hours), HOLIDAYS) == expected


@pytest.mark.parametrize(
    ("start", "end", "minutes"),
    [
        ("2027-03-03 09:15", "2027-03-03 10:00", 45),
        ("2027-03-05 16:30", "2027-03-08 09:30", 120),
        ("2027-03-06 09:00", "2027-03-07 18:00", 0),  # a weekend
        ("2027-03-03 17:30", "2027-03-04 07:30", 0),  # one night
        ("2027-03-25 16:00", "2027-03-30 09:00", 120),  # over Easter
    ],
)
def test_working_time_between(start, end, minutes):
    assert working_time_between(harare(start), harare(end), HOLIDAYS) == timedelta(minutes=minutes)


@pytest.mark.parametrize(
    ("due", "paused", "resumed", "new_due"),
    [
        # Two working hours of waiting move the deadline two working hours later.
        ("2027-03-03 12:00", "2027-03-03 10:00", "2027-03-03 12:00", "2027-03-03 14:00"),
        ("2027-03-03 15:00", "2027-03-03 10:00", "2027-03-03 12:00", "2027-03-03 17:00"),
        ("2027-03-03 16:00", "2027-03-03 10:00", "2027-03-03 12:00", "2027-03-04 09:00"),
        # Friday 16:00 to Monday 09:00 is two working hours, not a whole weekend.
        ("2027-03-08 10:00", "2027-03-05 16:00", "2027-03-08 09:00", "2027-03-08 12:00"),
        # Waiting only at the weekend, or overnight, changes nothing.
        ("2027-03-08 12:00", "2027-03-06 09:00", "2027-03-07 20:00", "2027-03-08 12:00"),
        ("2027-03-04 12:00", "2027-03-03 18:00", "2027-03-04 07:00", "2027-03-04 12:00"),
        # Across Easter.
        ("2027-03-30 10:00", "2027-03-25 16:00", "2027-03-30 09:00", "2027-03-30 12:00"),
        # Already late when it paused, so it stays late.
        ("2027-03-03 09:00", "2027-03-03 10:00", "2027-03-09 10:00", "2027-03-03 09:00"),
    ],
)
def test_due_time_after_a_pause(due, paused, resumed, new_due):
    result = due_after_pause(harare(due), harare(paused), harare(resumed), HOLIDAYS)

    assert result == harare(new_due)


DUE = datetime(2027, 3, 8, 12, tzinfo=UTC)
MINUTE = timedelta(minutes=1)


@pytest.mark.parametrize(
    ("done_at", "now", "state"),
    [
        (None, DUE, ""),
        (None, DUE + MINUTE, "Overdue"),
        (DUE, DUE + MINUTE, "Met"),
        (DUE + MINUTE, DUE + MINUTE, "Missed"),
    ],
)
def test_deadline_state(done_at, now, state):
    assert Deadline("Resolution", DUE, done_at).state(now) == state


@pytest.mark.parametrize(
    ("paused_at", "state"), [(DUE - MINUTE, "Paused"), (DUE, "Paused"), (DUE + MINUTE, "Overdue")]
)
def test_paused_deadline_is_judged_by_when_it_paused(paused_at, state):
    a_week_later = DUE + timedelta(days=7)

    assert Deadline("Resolution", DUE, None, paused_at).state(a_week_later) == state


def test_ticket_without_a_deadline_is_never_overdue():
    assert Deadline("Resolution", None, None).state(DUE) == ""
