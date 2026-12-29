"""The resolution clock stops while waiting on the user, and once resolved."""

from datetime import UTC, datetime, timedelta

import pytest
from psycopg import errors

from app.services import working
from app.services.deadlines import (
    add_working_time,
    due_after_pause,
    harare_time,
    load_holidays,
)
from app.services.passwords import hash_password
from tests.login_helpers import EMAIL as RUDO
from tests.login_helpers import PASSWORD, log_in
from tests.test_routing import new_ticket
from tests.test_work_ticket import TARIRO, get_staff, history, move_to, read

WEEK = timedelta(days=7)


@pytest.fixture
def tariro(staff_db):
    return get_staff(staff_db, TARIRO)


@pytest.fixture
def ticket_id(staff_db):
    return new_ticket(staff_db)[0]


def go_back_a_week(db):
    """Pretend that everything on the ticket happened a week earlier."""
    db.execute(
        """
        UPDATE tickets SET created_at = created_at - %(week)s,
            response_due_at = response_due_at - %(week)s,
            resolution_due_at = resolution_due_at - %(week)s,
            clock_paused_at = clock_paused_at - %(week)s, resolved_at = resolved_at - %(week)s
        """,
        {"week": WEEK},
    )


@pytest.mark.parametrize("next_status", ["In progress", "Resolved"])
def test_waiting_time_is_added_to_the_deadline(staff_db, ticket_id, tariro, next_status):
    move_to(staff_db, ticket_id, "Waiting on user")
    go_back_a_week(staff_db)
    old_due, paused_at = read(staff_db, "resolution_due_at, clock_paused_at")

    working.change_status(staff_db, ticket_id, tariro, next_status)

    new_due, resumed_at, still_paused = read(
        staff_db, "resolution_due_at, updated_at, clock_paused_at"
    )
    assert new_due == due_after_pause(old_due, paused_at, resumed_at, load_holidays(staff_db))
    assert new_due > old_due
    assert still_paused is None
    assert history(staff_db)[-1] == (
        "Tariro Sample", "resolution_due_changed", harare_time(old_due), harare_time(new_due)
    )


def test_reopening_continues_with_the_time_that_was_left(staff_db, ticket_id, tariro):
    move_to(staff_db, ticket_id, "Resolved")
    go_back_a_week(staff_db)
    old_due, resolved_at = read(staff_db, "resolution_due_at, resolved_at")

    working.change_status(staff_db, ticket_id, tariro, "In progress")

    new_due, reopened_at = read(staff_db, "resolution_due_at, updated_at")
    assert new_due == due_after_pause(old_due, resolved_at, reopened_at, load_holidays(staff_db))
    assert new_due > old_due


def test_pause_too_short_to_show_adds_no_history_line(staff_db, ticket_id, tariro):
    move_to(staff_db, ticket_id, "Waiting on user")
    # Whole minutes, and a pause that starts now, so only a moment passes. The
    # deadline is counted in working time, so it never lands on a weekend or holiday.
    due_at = add_working_time(datetime.now(UTC), timedelta(hours=45), load_holidays(staff_db))
    staff_db.execute(
        "UPDATE tickets SET clock_paused_at = now(), resolution_due_at = %s",
        (due_at.replace(second=0, microsecond=0),),
    )

    working.change_status(staff_db, ticket_id, tariro, "In progress")

    assert "resolution_due_changed" not in [kind for _, kind, *_ in history(staff_db)]


def test_closing_does_not_move_the_deadline(staff_db, ticket_id, tariro):
    move_to(staff_db, ticket_id, "Resolved")
    go_back_a_week(staff_db)
    old_due = read(staff_db, "resolution_due_at")

    working.change_status(staff_db, ticket_id, tariro, "Closed")

    assert read(staff_db, "resolution_due_at") == old_due


def test_waiting_does_not_move_the_response_deadline(staff_db, ticket_id, tariro):
    move_to(staff_db, ticket_id, "Waiting on user")
    go_back_a_week(staff_db)
    old_due = read(staff_db, "response_due_at")

    working.change_status(staff_db, ticket_id, tariro, "In progress")

    assert read(staff_db, "response_due_at") == old_due


def test_pausing_does_not_rescue_an_overdue_ticket(staff_db, ticket_id, tariro):
    late = datetime.now(UTC) - timedelta(days=1)
    staff_db.execute("UPDATE tickets SET resolution_due_at = %s", (late,))
    move_to(staff_db, ticket_id, "Waiting on user")

    working.change_status(staff_db, ticket_id, tariro, "In progress")

    assert read(staff_db, "resolution_due_at") == (late,)


def test_ticket_without_a_deadline_can_still_wait(staff_db, ticket_id, tariro):
    staff_db.execute("UPDATE tickets SET resolution_due_at = NULL")
    move_to(staff_db, ticket_id, "Waiting on user")

    working.change_status(staff_db, ticket_id, tariro, "In progress")

    assert read(staff_db, "status, resolution_due_at") == ("In progress", None)


def test_database_refuses_a_waiting_ticket_with_no_pause_time(staff_db, ticket_id):
    move_to(staff_db, ticket_id, "Waiting on user")

    with pytest.raises(errors.CheckViolation, match="clock_is_paused_only_while_waiting"):
        staff_db.execute("UPDATE tickets SET clock_paused_at = NULL")


def test_pages_say_the_clock_is_paused(client_with_db, staff_db, ticket_id, tariro):
    staff_db.execute("UPDATE staff SET password_hash = %s", (hash_password(PASSWORD),))
    working.add_comment(staff_db, ticket_id, tariro, "Which printer?", is_internal=False)
    move_to(staff_db, ticket_id, "Waiting on user")
    go_back_a_week(staff_db)
    reference = read(staff_db, "reference")[0]

    log_in(client_with_db, TARIRO)
    queue = client_with_db.get("/queue").text
    assert "Paused" in queue
    assert "Overdue" not in queue

    client_with_db.cookies.clear()
    log_in(client_with_db, RUDO)
    assert "Paused until the user replies" in client_with_db.get(f"/tickets/{reference}").text
