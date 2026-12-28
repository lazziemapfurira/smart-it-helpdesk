"""The queue: only support staff may open it, and its filters find the right tickets."""

import re
from datetime import UTC, datetime, timedelta

import pytest

from app.services import queue
from app.services.passwords import hash_password
from tests.login_helpers import PASSWORD, log_in

TECHNICIAN = "tariro.sample@musasaridge.example"
OTHER_TECHNICIAN = "kudzai.sample@musasaridge.example"
ADMIN = "farai.demo@musasaridge.example"
START = datetime(2027, 3, 1, 22, 30, tzinfo=UTC)  # already 2 March, 00:30, in Harare


def add_ticket(db, number, title, requester="rudo", category="Hardware", status="New", assignee=None):
    done = START if status in ("Resolved", "Closed") else None
    db.execute(
        """
        INSERT INTO tickets (reference, requester_id, category_id, title, description, impact,
                             urgency, status, assignee_id, created_at, resolved_at, closed_at)
        VALUES (%s, (SELECT staff_id FROM staff WHERE email = %s),
                (SELECT category_id FROM categories WHERE name = %s), %s, 'Details', 'One person',
                'Low', %s, (SELECT staff_id FROM staff WHERE email = %s), %s, %s, %s)
        """,
        (
            f"HD-2027-{number:05d}", f"{requester}.example@musasaridge.example", category, title,
            status, assignee, START + timedelta(minutes=number), done,
            done if status == "Closed" else None,
        ),
    )


@pytest.fixture
def tickets_db(staff_db):
    # Added newest first, to prove that the queue does the sorting.
    add_ticket(staff_db, 5, "Old laptop", status="Closed", assignee=TECHNICIAN)
    add_ticket(staff_db, 4, "Mouse replaced", status="Resolved", assignee=TECHNICIAN)
    add_ticket(staff_db, 3, "Wi-Fi drops", "chipo", "Network", "In progress", OTHER_TECHNICIAN)
    add_ticket(staff_db, 2, "Disk 100% full", "tino", status="Assigned", assignee=TECHNICIAN)
    add_ticket(staff_db, 1, "Printer jam", category="Printing")
    staff_db.execute(
        "UPDATE staff SET password_hash = %s WHERE email IN (%s, %s)",
        (hash_password(PASSWORD), TECHNICIAN, ADMIN),
    )
    return staff_db


@pytest.fixture
def technician(client_with_db, tickets_db):
    log_in(client_with_db, TECHNICIAN)
    return client_with_db


def shown(client, **filters):
    """Return the ticket numbers on the page, in the order shown."""
    page = client.get("/queue", params=filters)
    assert page.status_code == 200
    return [int(number) for number in re.findall(r">HD-2027-(\d{5})<", page.text)]


def test_requester_is_refused(client_with_db, tickets_db):
    log_in(client_with_db)

    response = client_with_db.get("/queue")

    assert response.status_code == 403
    assert "HD-2027" not in response.text
    assert 'href="/queue"' not in client_with_db.get("/").text


def test_logged_out_visitor_is_sent_to_login(client_with_db, tickets_db):
    response = client_with_db.get("/queue")

    assert response.status_code == 303
    assert response.headers["location"] == "/login"


@pytest.mark.parametrize("email", [TECHNICIAN, ADMIN])
def test_support_staff_can_open_it(client_with_db, tickets_db, email):
    log_in(client_with_db, email)

    assert 'href="/queue"' in client_with_db.get("/").text
    assert shown(client_with_db) == [1, 2, 3]


def test_losing_the_role_ends_access_at_once(technician, tickets_db):
    tickets_db.execute(
        "UPDATE staff SET role = 'requester', team_id = NULL WHERE email = %s", (TECHNICIAN,)
    )

    assert technician.get("/queue").status_code == 403


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        ({"status": "all"}, [1, 2, 3, 4, 5]),
        ({"status": "Resolved"}, [4]),
        ({"status": "In progress"}, [3]),
        ({"assigned": "nobody"}, [1]),
        ({"assigned": "me"}, [2]),
        ({"assigned": "me", "status": "all"}, [2, 4, 5]),
        ({"search": "PRINTER"}, [1]),
        ({"search": " hd-2027-00003 "}, [3]),
        ({"search": "chipo"}, [3]),
        ({"search": "%"}, [2]),  # a real percent sign, not a wildcard
        ({"search": "_"}, []),
        ({"search": "' OR 1=1 --"}, []),
        ({"search": "laptop"}, []),  # closed, so hidden until asked for
        ({"search": "laptop", "status": "all"}, [5]),
        # Values the page never offers are ignored.
        ({"status": "Lost", "category_id": "abc", "assigned": "x", "search": "\x00",
          "priority": "P9", "team_id": "abc"}, [1, 2, 3]),
    ],
)
def test_search_and_filters(technician, filters, expected):
    assert shown(technician, **filters) == expected


def test_category_filter(technician, tickets_db):
    category_id = tickets_db.execute(
        "SELECT category_id FROM categories WHERE name = 'Network'"
    ).fetchone()[0]

    assert shown(technician, category_id=category_id) == [3]


def test_most_urgent_comes_first_then_oldest(technician, tickets_db):
    tickets_db.execute("UPDATE tickets SET priority = 'P1' WHERE title = 'Wi-Fi drops'")
    tickets_db.execute("UPDATE tickets SET priority = 'P3' WHERE title = 'Disk 100% full'")

    assert shown(technician) == [3, 2, 1]  # ticket 1 has no priority, so it comes last
    assert shown(technician, priority="P1") == [3]


def test_team_filter(technician, tickets_db):
    team_id = tickets_db.execute("SELECT team_id FROM teams WHERE name = 'Applications'").fetchone()[0]
    tickets_db.execute("UPDATE tickets SET team_id = %s WHERE title = 'Printer jam'", (team_id,))

    assert shown(technician, team_id=team_id) == [1]


def test_long_list_says_how_many_are_hidden(technician, monkeypatch):
    monkeypatch.setattr(queue, "MOST_SHOWN", 2)

    assert shown(technician) == [1, 2]
    assert "Showing the first 2 of 3 tickets" in technician.get("/queue").text


def test_times_are_shown_in_harare(technician, tickets_db):
    tickets_db.execute("UPDATE tickets SET response_due_at = created_at WHERE title = 'Printer jam'")

    assert "2 Mar 2027, 00:31" in technician.get("/queue").text


def test_typed_text_cannot_add_html(technician, tickets_db):
    add_ticket(tickets_db, 6, "<script>alert(1)</script>")

    page = technician.get("/queue", params={"search": "<script>"}).text

    assert "&lt;script&gt;alert(1)" in page
    assert "<script>" not in page
