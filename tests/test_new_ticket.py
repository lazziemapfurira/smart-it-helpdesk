"""Logging a request: the form is checked, numbered safely and recorded."""

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as StillWaiting
from datetime import UTC, datetime

import pytest

from app.database import connect
from app.dependencies import database_settings
from app.services.tickets import (
    LONGEST_DESCRIPTION,
    LONGEST_TITLE,
    NewTicket,
    create_ticket,
    next_reference,
)
from tests.login_helpers import EMAIL, log_in, read_token


@pytest.fixture
def rudo(client_with_db, staff_db):
    """A browser where Rudo, a requester, is logged in."""
    log_in(client_with_db)
    return client_with_db


def send_request(client, db, **changes):
    category_id = db.execute(
        "SELECT category_id FROM categories WHERE name = 'Not sure'"
    ).fetchone()[0]
    form = {
        "form_token": read_token(client.get("/tickets/new")),
        "title": "Printer jam",
        "description": "Paper is stuck.",
        "category_id": str(category_id),
        "impact": "One person",
        "urgency": "Low",
        **changes,
    }
    return client.post("/tickets/new", data=form)


def count_tickets(db):
    return db.execute("SELECT count(*) FROM tickets").fetchone()[0]


def test_form_offers_every_category(rudo, staff_db):
    page = rudo.get("/tickets/new").text

    for (name,) in staff_db.execute("SELECT name FROM categories").fetchall():
        assert f">{name}</option>" in page


def test_valid_request_is_saved_for_the_logged_in_person(rudo, staff_db):
    response = send_request(rudo, staff_db, title="  Printer jam ", description="Line 1\r\nLine 2")

    assert response.status_code == 303
    row = staff_db.execute(
        """
        SELECT s.email, c.name, t.title, t.description, t.impact, t.urgency, t.status
        FROM tickets t JOIN staff s ON s.staff_id = t.requester_id JOIN categories c USING (category_id)
        """
    ).fetchall()
    assert row == [
        (EMAIL, "Not sure", "Printer jam", "Line 1\nLine 2", "One person", "Low", "New")
    ]


def test_form_cannot_choose_another_requester(rudo, staff_db):
    other_id = staff_db.execute(
        "SELECT staff_id FROM staff WHERE email = 'tino.example@musasaridge.example'"
    ).fetchone()[0]

    send_request(rudo, staff_db, requester_id=str(other_id), staff_id=str(other_id))

    owner = staff_db.execute("SELECT email FROM staff JOIN tickets ON requester_id = staff_id")
    assert owner.fetchall() == [(EMAIL,)]


def test_new_ticket_has_one_history_row(rudo, staff_db):
    send_request(rudo, staff_db)

    rows = staff_db.execute(
        """
        SELECT s.email, e.event_type, e.old_value, e.new_value, e.created_at = t.created_at
        FROM ticket_events e JOIN tickets t USING (ticket_id) JOIN staff s ON s.staff_id = e.actor_id
        """
    ).fetchall()
    assert rows == [(EMAIL, "created", None, "New", True)]


def test_reference_is_shown_once(rudo, staff_db):
    send_request(rudo, staff_db)
    reference = staff_db.execute("SELECT reference FROM tickets").fetchone()[0]

    assert reference in rudo.get("/").text
    assert reference not in rudo.get("/").text


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("title", "", "Enter a short title."),
        ("title", "   ", "Enter a short title."),
        ("title", "\x00", "Enter a short title."),
        ("title", "x" * (LONGEST_TITLE + 1), "Keep the title to"),
        ("description", " \r\n ", "Describe the problem."),
        ("description", "x" * (LONGEST_DESCRIPTION + 1), "Keep the description to"),
        ("category_id", "", "Choose a category."),
        ("category_id", "-1", "Choose a category."),
        ("category_id", "1 OR 1=1", "Choose a category."),
        ("impact", "Everyone", "Choose who is affected."),
        ("urgency", "Critical", "Choose how badly work is blocked."),
    ],
)
def test_bad_field_is_explained_and_nothing_is_saved(rudo, staff_db, field, value, message):
    response = send_request(rudo, staff_db, **{field: value})

    assert response.status_code == 422
    assert message in response.text
    assert response.text.count('class="field-error"') == 1
    assert count_tickets(staff_db) == 0


def test_longest_allowed_text_is_accepted(rudo, staff_db):
    response = send_request(
        rudo, staff_db, title="x" * LONGEST_TITLE, description="x" * LONGEST_DESCRIPTION
    )

    assert response.status_code == 303


def test_answers_are_kept_and_escaped_after_a_mistake(rudo, staff_db):
    page = send_request(
        rudo, staff_db, title="", description="<script>alert(1)</script>", urgency="High"
    ).text

    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    assert "<script>" not in page
    for chosen in ("Not sure", "One person", "High"):
        assert f" selected>{chosen}</option>" in page


def test_sending_the_same_request_twice_makes_one_ticket(rudo, staff_db):
    send_request(rudo, staff_db)
    reference = staff_db.execute("SELECT reference FROM tickets").fetchone()[0]
    send_request(rudo, staff_db)

    assert count_tickets(staff_db) == 1
    assert reference in rudo.get("/").text


def test_a_different_request_is_not_a_repeat(rudo, staff_db):
    send_request(rudo, staff_db)
    send_request(rudo, staff_db, title="Printer jam again")

    assert count_tickets(staff_db) == 2


def test_same_request_from_another_person_is_not_a_repeat(rudo, staff_db):
    send_request(rudo, staff_db)
    staff_db.execute(
        "UPDATE tickets SET requester_id ="
        " (SELECT staff_id FROM staff WHERE email = 'tino.example@musasaridge.example')"
    )
    send_request(rudo, staff_db)

    assert count_tickets(staff_db) == 2


def test_same_request_later_is_a_new_ticket(rudo, staff_db):
    send_request(rudo, staff_db)
    staff_db.execute("UPDATE tickets SET created_at = created_at - interval '61 seconds'")
    send_request(rudo, staff_db)

    assert count_tickets(staff_db) == 2


def test_double_click_makes_one_ticket(committed_staff):
    first, second = connect(database_settings), connect(database_settings)
    second.execute("SET lock_timeout = '10s'")
    try:
        staff_id = first.execute("SELECT staff_id FROM staff WHERE email = %s", (EMAIL,)).fetchone()[0]
        category_id = first.execute("SELECT min(category_id) FROM categories").fetchone()[0]
        ticket = NewTicket("Printer jam", "Paper is stuck.", str(category_id), "One person", "Low")

        with ThreadPoolExecutor(max_workers=1) as background:
            reference = create_ticket(first, staff_id, ticket)
            waiting = background.submit(create_ticket, second, staff_id, ticket)
            with pytest.raises(StillWaiting):
                waiting.result(timeout=0.5)
            first.commit()
            assert waiting.result(timeout=10) == reference
        second.commit()
        assert count_tickets(second) == 1
    finally:
        first.close()
        second.close()


def test_logged_out_visitor_is_sent_to_login(client_with_db, staff_db):
    response = client_with_db.get("/tickets/new")

    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_logged_out_visitor_cannot_send_a_request(client_with_db, staff_db):
    token = read_token(client_with_db.get("/login"))

    response = client_with_db.post("/tickets/new", data={"form_token": token, "title": "Hello"})

    assert response.headers["location"] == "/login"
    assert count_tickets(staff_db) == 0


def test_request_without_our_token_is_refused(rudo, staff_db):
    assert send_request(rudo, staff_db, form_token="made-up").status_code == 403
    assert count_tickets(staff_db) == 0


def test_numbers_restart_each_year_in_harare_time(db):
    # Harare is two hours ahead of UTC, so its new year starts at 22:00 UTC.
    before = datetime(2090, 12, 31, 21, 59, tzinfo=UTC)
    after = datetime(2090, 12, 31, 22, 0, tzinfo=UTC)

    assert next_reference(db, before) == "HD-2090-00001"
    assert next_reference(db, before) == "HD-2090-00002"
    assert next_reference(db, after) == "HD-2091-00001"


@pytest.mark.parametrize(
    ("first_is_saved", "second_reference"), [(True, "HD-2095-00002"), (False, "HD-2095-00001")]
)
def test_two_people_submitting_together(fresh_tables, first_is_saved, second_reference):
    moment = datetime(2095, 6, 1, tzinfo=UTC)
    # Two real connections, because one connection cannot compete with itself.
    first, second = connect(database_settings), connect(database_settings)
    second.execute("SET lock_timeout = '10s'")  # so a fault cannot hang the tests
    try:
        with ThreadPoolExecutor(max_workers=1) as background:
            assert next_reference(first, moment) == "HD-2095-00001"
            waiting = background.submit(next_reference, second, moment)
            with pytest.raises(StillWaiting):
                waiting.result(timeout=0.5)

            first.commit() if first_is_saved else first.rollback()
            assert waiting.result(timeout=10) == second_reference
    finally:
        second.rollback()
        second.close()
        first.rollback()
        # This test really commits, so it clears up its own counter.
        first.execute("DELETE FROM ticket_counters WHERE year = 2095")
        first.commit()
        first.close()
