"""Tickets store their due times, and the pages show them."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.services import working
from app.services.deadlines import harare_time, load_holidays, work_out_deadlines
from app.services.passwords import hash_password
from scripts.set_old_deadlines import set_old_deadlines
from tests.login_helpers import PASSWORD, log_in
from tests.test_routing import new_ticket
from tests.test_work_ticket import TARIRO, get_staff, read

FRIDAY_1630 = datetime(2027, 3, 5, 14, 30, tzinfo=UTC)  # 16:30 in Harare


def test_p2_logged_on_friday_uses_the_targets_in_the_database(staff_db):
    assert work_out_deadlines(staff_db, "P2", FRIDAY_1630) == (
        datetime(2027, 3, 8, 7, 30, tzinfo=UTC),  # Monday 09:30 in Harare
        datetime(2027, 3, 8, 14, 30, tzinfo=UTC),  # Monday 16:30 in Harare
    )


def test_holidays_in_the_database_are_skipped(staff_db):
    staff_db.execute("INSERT INTO holidays VALUES ('2027-03-08', 'Test holiday')")

    response_due, _ = work_out_deadlines(staff_db, "P2", FRIDAY_1630)

    assert response_due == datetime(2027, 3, 9, 7, 30, tzinfo=UTC)


def test_starter_holidays_are_all_weekdays(staff_db):
    holidays = load_holidays(staff_db)

    assert len(holidays) == 21
    assert all(day.weekday() < 5 for day in holidays)
    assert date(2027, 9, 15) in holidays  # Munhumutapa Day


def test_new_ticket_stores_its_due_times(staff_db):
    new_ticket(staff_db, impact="One department", urgency="High")

    created_at, *due = read(staff_db, "created_at, response_due_at, resolution_due_at")

    assert None not in due
    assert tuple(due) == work_out_deadlines(staff_db, "P2", created_at)


def test_ticket_is_saved_even_without_a_target(staff_db):
    staff_db.execute("DELETE FROM sla_targets")
    new_ticket(staff_db)

    assert read(staff_db, "response_due_at, resolution_due_at") == (None, None)


def test_old_open_ticket_gets_due_times_once_from_when_it_was_logged(staff_db):
    new_ticket(staff_db, impact="One department", urgency="High")
    staff_db.execute(
        "UPDATE tickets SET created_at = %s, response_due_at = NULL, resolution_due_at = NULL",
        (FRIDAY_1630,),
    )

    assert len(set_old_deadlines(staff_db)) == 1
    assert set_old_deadlines(staff_db) == []

    due = read(staff_db, "response_due_at, resolution_due_at")
    assert due == work_out_deadlines(staff_db, "P2", FRIDAY_1630)
    events = staff_db.execute(
        "SELECT actor_id, event_type, new_value FROM ticket_events ORDER BY event_id OFFSET 1"
    ).fetchall()
    assert events == [
        (None, "response_due_changed", "8 Mar 2027, 09:30"),
        (None, "resolution_due_changed", "8 Mar 2027, 16:30"),
    ]


def test_old_resolved_ticket_is_left_alone(staff_db):
    ticket_id, *_ = new_ticket(staff_db)
    tariro = get_staff(staff_db, TARIRO)
    working.assign(staff_db, ticket_id, tariro, str(tariro.staff_id))
    working.change_status(staff_db, ticket_id, tariro, "Resolved")
    staff_db.execute("UPDATE tickets SET response_due_at = NULL, resolution_due_at = NULL")

    assert set_old_deadlines(staff_db) == []


@pytest.fixture
def technician(client_with_db, staff_db):
    staff_db.execute("UPDATE staff SET password_hash = %s", (hash_password(PASSWORD),))
    log_in(client_with_db, TARIRO)
    return client_with_db


def test_queue_shows_the_response_first_then_the_resolution(technician, staff_db):
    ticket_id, *_ = new_ticket(staff_db)
    past, future = datetime.now(UTC) - timedelta(days=1), datetime.now(UTC) + timedelta(days=9)
    staff_db.execute("UPDATE tickets SET response_due_at = %s, resolution_due_at = %s", (past, future))

    page = technician.get("/queue").text
    assert harare_time(past) in page
    assert "Overdue" in page

    working.add_comment(staff_db, ticket_id, get_staff(staff_db, TARIRO), "Hello", is_internal=False)

    page = technician.get("/queue").text
    assert harare_time(future) in page
    assert "Overdue" not in page


def test_ticket_page_shows_both_due_times_and_their_state(technician, staff_db):
    new_ticket(staff_db)
    past, future = datetime.now(UTC) - timedelta(days=1), datetime.now(UTC) + timedelta(days=9)
    staff_db.execute(
        "UPDATE tickets SET response_due_at = %s, resolution_due_at = %s, first_responded_at = now()",
        (past, future),
    )
    reference = read(staff_db, "reference")[0]

    page = technician.get(f"/tickets/{reference}").text

    assert harare_time(past) in page
    assert harare_time(future) in page
    assert "Missed" in page
    assert "Overdue" not in page
