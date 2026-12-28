"""People see only the tickets, notes and history that they are allowed to."""

import pytest

from app.services.passwords import hash_password
from tests.login_helpers import EMAIL, PASSWORD, log_in

OTHER_REQUESTER = "tino.example@musasaridge.example"
TECHNICIAN = "tariro.sample@musasaridge.example"
ADMIN = "farai.demo@musasaridge.example"


def staff_id(db, email):
    return db.execute("SELECT staff_id FROM staff WHERE email = %s", (email,)).fetchone()[0]


def add_ticket(db, number, title, requester=EMAIL):
    ticket_id = db.execute(
        """
        INSERT INTO tickets (reference, requester_id, category_id, title, description, impact, urgency)
        VALUES (%s, %s, (SELECT category_id FROM categories WHERE name = 'Printing'),
                %s, 'Paper is stuck.', 'One person', 'Low')
        RETURNING ticket_id
        """,
        (f"HD-2027-{number:05d}", staff_id(db, requester), title),
    ).fetchone()[0]
    add_event(db, ticket_id, requester, "created")
    return ticket_id


def add_event(db, ticket_id, actor, event_type):
    db.execute(
        "INSERT INTO ticket_events (ticket_id, actor_id, event_type, new_value) VALUES (%s, %s, %s, 'New')",
        (ticket_id, staff_id(db, actor), event_type),
    )


def add_comment(db, ticket_id, author, body, is_internal):
    db.execute(
        "INSERT INTO ticket_comments (ticket_id, author_id, body, is_internal) VALUES (%s, %s, %s, %s)",
        (ticket_id, staff_id(db, author), body, is_internal),
    )


@pytest.fixture
def ticket_db(staff_db):
    """Rudo's ticket has a reply, an internal note and a private event. Tino has one too."""
    staff_db.execute("UPDATE staff SET password_hash = %s", (hash_password(PASSWORD),))
    rudos = add_ticket(staff_db, 1, "Printer jam")
    add_comment(staff_db, rudos, TECHNICIAN, "I am on my way.", is_internal=False)
    add_comment(staff_db, rudos, TECHNICIAN, "Third jam this week.", is_internal=True)
    add_event(staff_db, rudos, TECHNICIAN, "secret_kind")
    add_ticket(staff_db, 2, "Payroll question", OTHER_REQUESTER)
    return staff_db


@pytest.fixture
def open_as(client_with_db, ticket_db):
    def open_page(email, path):
        log_in(client_with_db, email)
        return client_with_db.get(path)

    return open_page


def test_requester_sees_own_ticket_with_replies(open_as):
    page = open_as(EMAIL, "/tickets/HD-2027-00001")

    assert page.status_code == 200
    for text in ("Printer jam", "Paper is stuck.", "I am on my way.", "Request sent, by Rudo Example"):
        assert text in page.text


def test_requester_never_sees_internal_notes_or_unlisted_events(open_as):
    page = open_as(EMAIL, "/tickets/HD-2027-00001").text

    assert "Third jam" not in page
    assert "Internal note" not in page
    assert "secret_kind" not in page


def test_requester_cannot_open_another_persons_ticket(open_as):
    page = open_as(EMAIL, "/tickets/HD-2027-00002")

    assert page.status_code == 404
    assert "Payroll" not in page.text
    assert "Tino" not in page.text


def test_someone_elses_ticket_looks_the_same_as_a_missing_one(open_as, client_with_db):
    someone_elses = open_as(EMAIL, "/tickets/HD-2027-00002")
    missing = client_with_db.get("/tickets/HD-2027-99999")

    assert missing.status_code == someone_elses.status_code == 404
    assert missing.text == someone_elses.text


@pytest.mark.parametrize("email", [TECHNICIAN, ADMIN])
def test_support_staff_see_every_ticket_in_full(open_as, client_with_db, email):
    page = open_as(email, "/tickets/HD-2027-00001").text

    for text in ("I am on my way.", "Third jam", "Internal note", "secret_kind"):
        assert text in page
    assert client_with_db.get("/tickets/HD-2027-00002").status_code == 200


@pytest.mark.parametrize("path", ["/tickets", "/tickets/HD-2027-00001"])
def test_logged_out_visitor_is_sent_to_login(client_with_db, ticket_db, path):
    response = client_with_db.get(path)

    assert response.status_code == 303
    assert response.headers["location"] == "/login"


@pytest.mark.parametrize("reference", ["nonsense", "%00", "HD-2027-00001'--"])
def test_nonsense_reference_is_not_found(open_as, reference):
    assert open_as(TECHNICIAN, f"/tickets/{reference}").status_code == 404


def test_my_requests_lists_only_my_own(open_as):
    page = open_as(EMAIL, "/tickets").text

    assert 'href="/tickets/HD-2027-00001"' in page
    assert "Payroll" not in page


def test_my_requests_is_only_my_own_even_for_support_staff(open_as):
    assert "You have not sent any requests yet." in open_as(TECHNICIAN, "/tickets").text


def test_my_requests_shows_newest_first(open_as, ticket_db):
    add_ticket(ticket_db, 3, "Second problem")
    ticket_db.execute(
        "UPDATE tickets SET created_at = created_at + interval '1 day' WHERE title = 'Second problem'"
    )

    page = open_as(EMAIL, "/tickets").text

    assert page.index("Second problem") < page.index("Printer jam")


def test_queue_links_to_each_ticket(open_as):
    assert 'href="/tickets/HD-2027-00002"' in open_as(TECHNICIAN, "/queue").text


def test_typed_text_cannot_add_html(open_as, client_with_db, ticket_db):
    ticket_id = add_ticket(ticket_db, 4, "<script>title</script>")
    ticket_db.execute(
        "UPDATE tickets SET description = '<script>text</script>' WHERE ticket_id = %s", (ticket_id,)
    )
    add_comment(ticket_db, ticket_id, EMAIL, "<script>reply</script>", is_internal=False)

    ticket_page = open_as(EMAIL, "/tickets/HD-2027-00004").text
    list_page = client_with_db.get("/tickets").text

    for text in ("title", "text", "reply"):
        assert f"&lt;script&gt;{text}" in ticket_page
    assert "&lt;script&gt;title" in list_page
    assert "<script>" not in ticket_page + list_page
