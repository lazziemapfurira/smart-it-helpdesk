"""The reporting views must agree with a separate calculation in Python."""

from collections import Counter
from datetime import UTC, date, datetime, timedelta
from statistics import median

import pytest

from app.services.deadlines import working_time_between
from scripts.build_demo_data import empty_database, save_tickets
from scripts.check_figures import CHECKS, can_read_private_data
from scripts.generate_tickets import HOLIDAY_DATES, SNAPSHOT, TARGETS, generate_tickets

HOW_MANY = 400


@pytest.fixture(scope="module")
def tickets():
    return generate_tickets(HOW_MANY)


@pytest.fixture
def report_db(staff_db, tickets):
    save_tickets(staff_db, tickets)
    return staff_db


def test_ticket_view_agrees_with_the_generator(report_db, tickets):
    rows = {
        row[0]: row[1:]
        for row in report_db.execute(
            """
            SELECT reference, is_open, resolution_result, response_result, was_reopened,
                   resolution_hours, team
            FROM reporting.tickets
            """
        ).fetchall()
    }
    as_of = max(event.at for t in tickets for event in t.events)

    def result(done_at, due_at, stopped_at=None):
        if done_at:
            return "Met" if done_at <= due_at else "Missed"
        return "Missed" if (stopped_at or as_of) > due_at else "Not due yet"

    assert len(rows) == HOW_MANY
    for t in tickets:
        is_open, resolution, response, was_reopened, hours, team = rows[t.reference]
        assert is_open == (t.status not in ("Resolved", "Closed"))
        assert resolution == result(t.resolved_at, t.resolution_due_at, t.clock_paused_at)
        assert response == result(t.first_responded_at, t.response_due_at)
        assert was_reopened == any(
            (e.old_value, e.new_value) == ("Resolved", "In progress") for e in t.events
        )
        assert team == t.team
        assert (hours is None) == (t.resolved_at is None)


def test_target_is_met_exactly_when_the_hours_fit_inside_it(report_db):
    """Two routes to one answer: the moving deadline, and the hours added up from the history."""
    rows = report_db.execute(
        "SELECT priority, resolution_hours, resolution_result FROM reporting.tickets"
        " WHERE resolution_hours IS NOT NULL"
    ).fetchall()

    assert {result for *_, result in rows} == {"Met", "Missed"}
    for priority, hours, result in rows:
        target = TARGETS[priority][1]
        if abs(hours - target) > 0.01:  # too close to call after rounding
            assert (hours < target) == (result == "Met")


def test_sql_working_hours_match_the_app(report_db):
    start = datetime(2026, 3, 30, 4, 10, tzinfo=UTC)  # the week of Easter 2026
    for step in range(20):
        begins = start + timedelta(hours=7 * step)
        ends = begins + timedelta(hours=13 * step, minutes=17)
        in_sql = report_db.execute("SELECT reporting.working_hours(%s, %s)", (begins, ends)).fetchone()[0]
        in_python = working_time_between(begins, ends, HOLIDAY_DATES) / timedelta(hours=1)
        assert float(in_sql) == pytest.approx(in_python)


def test_daily_backlog_matches_counting_from_the_history(report_db, tickets):
    def open_at(moment):
        count = 0
        for t in tickets:
            statuses = [
                e.new_value for e in t.events
                if e.event_type in ("created", "status_changed") and e.at < moment
            ]
            count += bool(statuses) and statuses[-1] not in ("Resolved", "Closed")
        return count

    totals = dict(
        report_db.execute(
            "SELECT date, sum(open_tickets) FROM reporting.daily_backlog GROUP BY date"
        ).fetchall()
    )
    for day in (date(2026, 1, 15), date(2026, 6, 8), date(2026, 9, 30)):
        midnight = datetime(day.year, day.month, day.day, 22, tzinfo=UTC)  # 00:00 in Harare
        assert totals[day] == open_at(midnight)
    still_open = report_db.execute(
        "SELECT count(*) FROM reporting.tickets WHERE is_open"
    ).fetchone()[0]
    assert totals[max(totals)] == still_open


def test_repeat_needs_the_same_department_and_title_within_30_days(report_db, tickets):
    expected = 0
    last_seen = {}
    for t in tickets:
        key = (t.department, t.title.lower())
        expected += key in last_seen and t.created_at - last_seen[key] <= timedelta(days=30)
        last_seen[key] = t.created_at

    found = report_db.execute("SELECT count(*) FROM reporting.tickets WHERE is_repeat").fetchone()[0]

    assert found == expected > 0


def test_dates_have_no_gaps_and_know_the_holidays(report_db, tickets):
    rows = dict(report_db.execute("SELECT date, is_working_day FROM reporting.dates").fetchall())

    assert len(rows) == (max(rows) - min(rows)).days + 1
    assert max(rows) <= SNAPSHOT.date()
    assert rows[date(2026, 4, 3)] is False  # Good Friday
    assert rows[date(2026, 4, 7)] is True


def test_headline_figures_match_python(report_db, tickets):
    title, names, query = CHECKS[0]
    figures = dict(zip(names, report_db.execute(query).fetchone()))
    hours = [
        hours for (hours,) in report_db.execute(
            "SELECT resolution_hours FROM reporting.tickets WHERE resolution_hours IS NOT NULL"
        ).fetchall()
    ]

    assert figures["Tickets logged"] == HOW_MANY
    assert figures["Open backlog"] == Counter(
        t.status in ("Resolved", "Closed") for t in tickets
    )[False]
    assert float(figures["Median hours"]) == pytest.approx(median(hours), abs=0.006)
    assert float(figures["Average hours"]) == pytest.approx(sum(hours) / len(hours), abs=0.006)


def test_every_check_runs(report_db):
    for _, names, query in CHECKS:
        rows = report_db.execute(query).fetchall()
        assert rows
        assert all(len(row) == len(names) for row in rows)


def test_views_leave_out_emails_and_passwords(report_db):
    columns = {
        name for (name,) in report_db.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = 'reporting'"
        ).fetchall()
    }

    assert not {name for name in columns if "email" in name or "password" in name}


def test_private_data_check_notices_an_account_with_access(report_db):
    assert can_read_private_data(report_db)  # the tests connect as the owner


def test_views_work_with_no_tickets(staff_db):
    assert staff_db.execute("SELECT count(*) FROM reporting.tickets").fetchone()[0] == 0
    assert staff_db.execute("SELECT count(*) FROM reporting.daily_backlog").fetchone()[0] == 0


def test_demo_builder_refuses_the_test_database(db):
    with pytest.raises(RuntimeError, match="Refusing"):
        empty_database(db)
