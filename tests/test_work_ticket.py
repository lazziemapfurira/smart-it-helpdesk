"""Working on a ticket: who may do what, which changes are allowed, and the history."""

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as StillWaiting

import pytest

from app.database import connect
from app.dependencies import database_settings
from app.services import working
from app.services.accounts import Staff
from app.services.passwords import hash_password
from app.services.tickets import NewTicket, create_ticket
from tests.login_helpers import EMAIL as RUDO
from tests.login_helpers import PASSWORD, log_in, read_token

TINO = "tino.example@musasaridge.example"
TARIRO = "tariro.sample@musasaridge.example"
KUDZAI = "kudzai.sample@musasaridge.example"
STATUSES = list(working.NEXT_STATUSES)

# How to take a new ticket to each status.
STEPS = {
    "New": [],
    "Assigned": ["Assigned"],
    "In progress": ["Assigned", "In progress"],
    "Waiting on user": ["Assigned", "Waiting on user"],
    "Resolved": ["Assigned", "Resolved"],
    "Closed": ["Assigned", "Resolved", "Closed"],
}


def get_staff(db, email):
    return Staff(
        *db.execute("SELECT staff_id, full_name, role FROM staff WHERE email = %s", (email,)).fetchone()
    )


def new_ticket(db):
    """Rudo sends a request. Returns its ID and reference."""
    category_id = db.execute("SELECT min(category_id) FROM categories").fetchone()[0]
    ticket = NewTicket("Printer jam", "Paper is stuck.", str(category_id), "One person", "Low")
    reference = create_ticket(db, get_staff(db, RUDO).staff_id, ticket)
    return db.execute(
        "SELECT ticket_id, reference FROM tickets WHERE reference = %s", (reference,)
    ).fetchone()


def move_to(db, ticket_id, status):
    tariro = get_staff(db, TARIRO)
    for step in STEPS[status]:
        if step == "Assigned":
            working.assign(db, ticket_id, tariro, str(tariro.staff_id))
        else:
            working.change_status(db, ticket_id, tariro, step)


def read(db, columns):
    return db.execute(f"SELECT {columns} FROM tickets").fetchone()  # columns come from this file


def history(db):
    return db.execute(
        """
        SELECT s.full_name, e.event_type, e.old_value, e.new_value
        FROM ticket_events e JOIN staff s ON s.staff_id = e.actor_id ORDER BY e.event_id
        """
    ).fetchall()


@pytest.fixture
def work_db(staff_db):
    staff_db.execute("UPDATE staff SET password_hash = %s", (hash_password(PASSWORD),))
    return staff_db


@pytest.fixture
def ticket(work_db):
    return new_ticket(work_db)


@pytest.fixture
def send_as(client_with_db, ticket):
    """Log in as someone and send one of the forms on Rudo's ticket."""

    def send(email, action, **form):
        client_with_db.cookies.clear()
        log_in(client_with_db, email)
        form = {"form_token": read_token(client_with_db.get("/")), **form}
        return client_with_db.post(f"/tickets/{ticket[1]}/{action}", data=form)

    return send


# The whole journey, in the browser


def test_ticket_goes_from_new_to_closed_with_a_complete_history(
    send_as, client_with_db, work_db, ticket
):
    kudzai_id = str(get_staff(work_db, KUDZAI).staff_id)
    responses = [
        send_as(TARIRO, "assign", assignee_id=kudzai_id),
        send_as(KUDZAI, "status", status="In progress"),
        send_as(KUDZAI, "note", body="Third jam this week."),
        send_as(KUDZAI, "reply", body="Please try it now."),
        send_as(RUDO, "reply", body="It works, thank you."),
        send_as(KUDZAI, "status", status="Resolved"),
        send_as(KUDZAI, "status", status="Closed"),
    ]

    assert [response.status_code for response in responses] == [303] * 7
    assert history(work_db) == [
        ("Rudo Example", "created", None, "New"),
        ("Tariro Sample", "assigned", None, "Kudzai Sample"),
        ("Tariro Sample", "team_changed", "Service Desk", "Infrastructure"),
        ("Tariro Sample", "status_changed", "New", "Assigned"),
        ("Kudzai Sample", "status_changed", "Assigned", "In progress"),
        ("Kudzai Sample", "internal_note_added", None, None),
        ("Kudzai Sample", "replied", None, None),
        ("Rudo Example", "replied", None, None),
        ("Kudzai Sample", "status_changed", "In progress", "Resolved"),
        ("Kudzai Sample", "status_changed", "Resolved", "Closed"),
    ]

    client_with_db.cookies.clear()
    log_in(client_with_db, RUDO)
    page = client_with_db.get(f"/tickets/{ticket[1]}").text
    assert "Please try it now." in page
    assert "Status changed from Resolved to Closed, by Kudzai Sample" in page
    assert "Third jam" not in page
    assert "nternal note" not in page  # neither the note nor its history row


# Permissions


@pytest.mark.parametrize("action", ["assign", "status", "note"])
def test_requester_cannot_do_support_work(send_as, work_db, action):
    before = read(work_db, "*")
    tariro_id = str(get_staff(work_db, TARIRO).staff_id)

    response = send_as(RUDO, action, assignee_id=tariro_id, status="Closed", body="Hello")

    assert response.status_code == 403
    assert read(work_db, "*") == before
    assert len(history(work_db)) == 1


def test_requester_cannot_reply_on_another_persons_ticket(send_as, work_db):
    response = send_as(TINO, "reply", body="Hello")

    assert response.status_code == 404
    assert "Printer jam" not in response.text
    assert len(history(work_db)) == 1


def test_requester_page_has_no_support_forms(client_with_db, ticket):
    log_in(client_with_db, RUDO)
    page = client_with_db.get(f"/tickets/{ticket[1]}").text

    assert f'action="/tickets/{ticket[1]}/reply"' in page
    for action in ("assign", "status", "note"):
        assert f"/{action}" not in page


@pytest.mark.parametrize("action", ["assign", "status", "reply", "note"])
def test_form_without_our_token_is_refused(send_as, work_db, action):
    assert send_as(TARIRO, action, form_token="made-up", body="Hello").status_code == 403
    assert len(history(work_db)) == 1


@pytest.mark.parametrize("action", ["assign", "status", "reply", "note"])
def test_logged_out_visitor_is_sent_to_login(client_with_db, work_db, ticket, action):
    token = read_token(client_with_db.get("/login"))

    response = client_with_db.post(
        f"/tickets/{ticket[1]}/{action}", data={"form_token": token, "body": "Hello"}
    )

    assert response.headers["location"] == "/login"
    assert len(history(work_db)) == 1


# Status rules


@pytest.mark.parametrize("old_status", STATUSES)
def test_only_listed_status_changes_are_allowed(work_db, ticket, old_status):
    move_to(work_db, ticket[0], old_status)
    tariro = get_staff(work_db, TARIRO)
    allowed = []

    for new_status in [*STATUSES, "Lost", ""]:
        try:
            with work_db.transaction(force_rollback=True):  # undo it before the next try
                working.change_status(work_db, ticket[0], tariro, new_status)
                assert read(work_db, "status") == (new_status,)
                allowed.append(new_status)
        except working.ChangeRefused:
            pass

    assert sorted(allowed) == sorted(
        {
            "New": [],
            "Assigned": ["In progress", "Waiting on user", "Resolved"],
            "In progress": ["Waiting on user", "Resolved"],
            "Waiting on user": ["In progress", "Resolved"],
            "Resolved": ["In progress", "Closed"],
            "Closed": [],
        }[old_status]
    )


def test_reopening_clears_the_resolved_time_and_closing_keeps_it(work_db, ticket):
    tariro = get_staff(work_db, TARIRO)
    move_to(work_db, ticket[0], "Resolved")
    assert read(work_db, "resolved_at IS NOT NULL, closed_at IS NULL") == (True, True)

    working.change_status(work_db, ticket[0], tariro, "In progress")
    assert read(work_db, "resolved_at, closed_at") == (None, None)

    working.change_status(work_db, ticket[0], tariro, "Resolved")
    resolved_at = read(work_db, "resolved_at")
    working.change_status(work_db, ticket[0], tariro, "Closed")
    assert read(work_db, "resolved_at") == resolved_at
    assert read(work_db, "closed_at IS NOT NULL") == (True,)


def test_refused_change_is_explained_on_the_page(send_as, work_db):
    response = send_as(TARIRO, "status", status="Closed")

    assert response.status_code == 422
    assert "Assign the ticket before changing its status." in response.text
    assert read(work_db, "status") == ("New",)


# Assigning


def test_reassigning_keeps_the_status_and_records_both_names(work_db, ticket):
    move_to(work_db, ticket[0], "In progress")
    kudzai = get_staff(work_db, KUDZAI)

    working.assign(work_db, ticket[0], kudzai, str(kudzai.staff_id))

    assert read(work_db, "status, assignee_id") == ("In progress", kudzai.staff_id)
    assert history(work_db)[-2] == ("Kudzai Sample", "assigned", "Tariro Sample", "Kudzai Sample")


def test_ticket_can_only_be_assigned_to_active_support_staff(work_db, ticket):
    work_db.execute("UPDATE staff SET is_active = false WHERE email = %s", (KUDZAI,))
    tariro = get_staff(work_db, TARIRO)

    for bad_id in (get_staff(work_db, TINO).staff_id, get_staff(work_db, KUDZAI).staff_id, -1, "", "x"):
        with pytest.raises(working.ChangeRefused, match="support team"):
            working.assign(work_db, ticket[0], tariro, str(bad_id))
    assert len(history(work_db)) == 1


@pytest.mark.parametrize("status", ["Assigned", "Resolved", "Closed"])
def test_pointless_or_late_assigning_is_refused(work_db, ticket, status):
    move_to(work_db, ticket[0], status)
    tariro = get_staff(work_db, TARIRO)
    # Assigned: to the person who already has it. Others: to someone new, too late.
    chosen = tariro if status == "Assigned" else get_staff(work_db, KUDZAI)
    before = history(work_db)

    with pytest.raises(working.ChangeRefused):
        working.assign(work_db, ticket[0], tariro, str(chosen.staff_id))
    assert history(work_db) == before


# Replies and notes


def test_first_response_is_the_first_public_support_reply(work_db, ticket):
    tariro, rudo = get_staff(work_db, TARIRO), get_staff(work_db, RUDO)

    working.add_comment(work_db, ticket[0], rudo, "Any news?", is_internal=False)
    working.add_comment(work_db, ticket[0], tariro, "Looks worn.", is_internal=True)
    assert read(work_db, "first_responded_at") == (None,)

    working.add_comment(work_db, ticket[0], tariro, "On my way.", is_internal=False)
    first = read(work_db, "first_responded_at")
    assert first != (None,)

    working.add_comment(work_db, ticket[0], tariro, "Nearly there.", is_internal=False)
    assert read(work_db, "first_responded_at") == first


def test_replying_to_your_own_request_is_not_a_response(work_db, ticket):
    tariro = get_staff(work_db, TARIRO)
    work_db.execute("UPDATE tickets SET requester_id = %s", (tariro.staff_id,))

    working.add_comment(work_db, ticket[0], tariro, "More detail.", is_internal=False)

    assert read(work_db, "first_responded_at") == (None,)


@pytest.mark.parametrize("is_internal", [False, True])
def test_double_click_adds_one_comment(work_db, ticket, is_internal):
    tariro = get_staff(work_db, TARIRO)
    for _ in range(2):
        working.add_comment(work_db, ticket[0], tariro, "On my way.", is_internal)

    assert work_db.execute("SELECT count(*) FROM ticket_comments").fetchone() == (1,)
    assert len(history(work_db)) == 2


def test_same_words_as_a_note_and_a_reply_are_both_kept(work_db, ticket):
    tariro = get_staff(work_db, TARIRO)
    for is_internal in (True, False):
        working.add_comment(work_db, ticket[0], tariro, "On my way.", is_internal)

    assert work_db.execute("SELECT count(*) FROM ticket_comments").fetchone() == (2,)


@pytest.mark.parametrize("action", ["reply", "note"])
@pytest.mark.parametrize("body", ["", "  \r\n ", "\x00", "x" * (working.LONGEST_COMMENT + 1)])
def test_empty_or_too_long_comment_is_refused(send_as, work_db, action, body):
    assert send_as(TARIRO, action, body=body).status_code == 422
    assert len(history(work_db)) == 1


@pytest.mark.parametrize("action", ["reply", "note"])
def test_closed_ticket_takes_no_comments_but_keeps_what_was_typed(send_as, work_db, ticket, action):
    move_to(work_db, ticket[0], "Closed")
    before = history(work_db)

    response = send_as(TARIRO, action, body="One <b>more</b> thing")

    assert response.status_code == 422
    assert "This ticket is closed" in response.text
    assert "One &lt;b&gt;more&lt;/b&gt; thing" in response.text
    assert history(work_db) == before


def test_service_also_refuses_internal_notes_from_requesters(work_db, ticket):
    with pytest.raises(working.ChangeRefused, match="Only the support team"):
        working.add_comment(work_db, ticket[0], get_staff(work_db, RUDO), "Hello", is_internal=True)


# Two people at once


def test_two_people_changing_one_ticket_take_turns(committed_staff):
    first, second = connect(database_settings), connect(database_settings)
    second.execute("SET lock_timeout = '10s'")
    try:
        ticket_id, _ = new_ticket(first)
        move_to(first, ticket_id, "Assigned")
        first.commit()
        tariro = get_staff(first, TARIRO)

        with ThreadPoolExecutor(max_workers=1) as background:
            working.change_status(first, ticket_id, tariro, "Resolved")
            waiting = background.submit(
                working.change_status, second, ticket_id, tariro, "In progress"
            )
            with pytest.raises(StillWaiting):
                waiting.result(timeout=0.5)
            first.commit()
            waiting.result(timeout=10)
        second.commit()

        # The second change saw the first, so the history joins up.
        assert [(old, new) for _, kind, old, new in history(second) if kind == "status_changed"] == [
            ("New", "Assigned"),
            ("Assigned", "Resolved"),
            ("Resolved", "In progress"),
        ]
    finally:
        first.close()
        second.close()
