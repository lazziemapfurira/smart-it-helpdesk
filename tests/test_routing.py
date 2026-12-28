"""Tickets get the right priority and team, from the rules in the roadmap."""

import pytest

from app.services import routing, working
from app.services.tickets import IMPACTS, URGENCIES, NewTicket, create_ticket
from scripts.route_old_tickets import route_old_tickets
from tests.login_helpers import EMAIL as RUDO
from tests.test_work_ticket import KUDZAI, TARIRO, get_staff, history, read

ADMIN = "farai.demo@musasaridge.example"


def new_ticket(db, category="Hardware", impact="One person", urgency="Low"):
    category_id = db.execute(
        "SELECT category_id FROM categories WHERE name = %s", (category,)
    ).fetchone()[0]
    ticket = NewTicket(f"{category} problem", "Details", str(category_id), impact, urgency)
    reference = create_ticket(db, get_staff(db, RUDO).staff_id, ticket)
    return db.execute(
        """
        SELECT t.ticket_id, t.priority, teams.name
        FROM tickets t LEFT JOIN teams USING (team_id) WHERE t.reference = %s
        """,
        (reference,),
    ).fetchone()


@pytest.mark.parametrize(
    ("impact", "urgency", "priority"),
    [
        ("Whole company", "High", "P1"),
        ("Whole company", "Medium", "P2"),
        ("Whole company", "Low", "P3"),
        ("One department", "High", "P2"),
        ("One department", "Medium", "P3"),
        ("One department", "Low", "P3"),
        ("One person", "High", "P3"),
        ("One person", "Medium", "P3"),
        ("One person", "Low", "P4"),
    ],
)
def test_priority_comes_from_impact_and_urgency(impact, urgency, priority):
    assert routing.work_out_priority(impact, urgency) == priority


def test_every_choice_on_the_form_has_a_priority():
    for impact in IMPACTS:
        for urgency in URGENCIES:
            assert routing.work_out_priority(impact, urgency) in routing.PRIORITIES


def test_each_category_goes_to_its_team(staff_db):
    expected = {
        "Hardware": "Service Desk",
        "Printing": "Service Desk",
        "Network": "Infrastructure",
        "Software": "Applications",
        "Email": "Applications",
        "Access and accounts": "Security and Access",
        "Security": "Security and Access",
        "Other": "Service Desk",
        "Not sure": "Service Desk",
    }

    assert {category: new_ticket(staff_db, category)[2] for category in expected} == expected


def test_new_ticket_stores_its_priority(staff_db):
    assert new_ticket(staff_db, impact="Whole company", urgency="High")[1] == "P1"


def test_changing_a_rule_in_the_database_changes_the_routing(staff_db):
    staff_db.execute(
        """
        UPDATE routing_rules SET team_id = (SELECT team_id FROM teams WHERE name = 'Infrastructure')
        WHERE category_id = (SELECT category_id FROM categories WHERE name = 'Hardware')
        """
    )

    assert new_ticket(staff_db, "Hardware")[2] == "Infrastructure"


def test_category_without_a_rule_still_saves_the_ticket(staff_db):
    staff_db.execute("DELETE FROM routing_rules")

    assert new_ticket(staff_db)[2] is None


def test_assigning_moves_the_ticket_to_that_persons_team(staff_db):
    ticket_id, _, team = new_ticket(staff_db, "Not sure")
    assert team == "Service Desk"
    kudzai = get_staff(staff_db, KUDZAI)

    working.assign(staff_db, ticket_id, kudzai, str(kudzai.staff_id))

    assert read(staff_db, "(SELECT name FROM teams WHERE team_id = tickets.team_id)") == ("Infrastructure",)
    assert ("Kudzai Sample", "team_changed", "Service Desk", "Infrastructure") in history(staff_db)


@pytest.mark.parametrize("email", [TARIRO, ADMIN])
def test_team_stays_when_the_assignee_is_in_it_or_has_none(staff_db, email):
    ticket_id, *_ = new_ticket(staff_db)
    person = get_staff(staff_db, email)

    working.assign(staff_db, ticket_id, person, str(person.staff_id))

    assert read(staff_db, "(SELECT name FROM teams WHERE team_id = tickets.team_id)") == ("Service Desk",)
    assert "team_changed" not in [kind for _, kind, *_ in history(staff_db)]


def make_old(db):
    db.execute("UPDATE tickets SET priority = NULL, team_id = NULL")


def test_old_open_ticket_is_routed_once_and_recorded(staff_db):
    new_ticket(staff_db, "Network", "One department", "High")
    make_old(staff_db)

    assert len(route_old_tickets(staff_db)) == 1
    assert route_old_tickets(staff_db) == []

    assert read(staff_db, "priority") == ("P2",)
    events = staff_db.execute(
        "SELECT actor_id, event_type, new_value FROM ticket_events ORDER BY event_id OFFSET 1"
    ).fetchall()
    assert events == [(None, "priority_set", "P2"), (None, "team_changed", "Infrastructure")]


def test_old_closed_ticket_is_left_alone(staff_db):
    ticket_id, *_ = new_ticket(staff_db)
    tariro = get_staff(staff_db, TARIRO)
    working.assign(staff_db, ticket_id, tariro, str(tariro.staff_id))
    working.change_status(staff_db, ticket_id, tariro, "Resolved")
    make_old(staff_db)

    assert route_old_tickets(staff_db) == []
    assert read(staff_db, "priority, team_id") == (None, None)
