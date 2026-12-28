"""The database itself must refuse data that breaks the rules."""

import pytest
from psycopg import errors


def add_staff(db, email="tariro@musasaridge.example", role="requester", team_id=None):
    return db.execute(
        """
        INSERT INTO staff (full_name, email, password_hash, role, department, team_id)
        VALUES ('Test Person', %s, 'not-a-real-hash', %s, 'Sales', %s)
        RETURNING staff_id
        """,
        (email, role, team_id),
    ).fetchone()[0]


def add_ticket(db, **changes):
    values = {
        "reference": "HD-2027-00001",
        "title": "Printer jam",
        "impact": "One person",
        "urgency": "Low",
        "status": "New",
        **changes,
    }
    values["requester_id"] = add_staff(db)
    values["category_id"] = db.execute(
        "INSERT INTO categories (name, sort_order) VALUES ('Test category', 1) RETURNING category_id"
    ).fetchone()[0]
    return db.execute(
        """
        INSERT INTO tickets
            (reference, requester_id, category_id, title, description, impact, urgency, status)
        VALUES
            (%(reference)s, %(requester_id)s, %(category_id)s, %(title)s, 'Paper is stuck.',
             %(impact)s, %(urgency)s, %(status)s)
        RETURNING ticket_id
        """,
        values,
    ).fetchone()[0]


def add_event(db):
    ticket_id = add_ticket(db)
    db.execute(
        "INSERT INTO ticket_events (ticket_id, event_type, new_value) VALUES (%s, 'created', 'New')",
        (ticket_id,),
    )


def test_a_valid_ticket_starts_as_new_with_phase_2_fields_empty(db):
    ticket_id = add_ticket(db)

    row = db.execute(
        "SELECT status, priority, team_id, response_due_at, resolution_due_at"
        " FROM tickets WHERE ticket_id = %s",
        (ticket_id,),
    ).fetchone()

    assert row == ("New", None, None, None, None)


@pytest.mark.parametrize(
    "bad_value",
    [
        {"reference": "HD-27-1"},
        {"title": "   "},
        {"impact": "Everyone"},
        {"urgency": "Critical"},
        {"status": "Lost"},
        {"status": "Assigned"},  # but nobody is assigned
    ],
)
def test_bad_ticket_values_are_refused(db, bad_value):
    with pytest.raises(errors.CheckViolation):
        add_ticket(db, **bad_value)


def test_resolved_ticket_needs_a_resolved_time(db):
    ticket_id = add_ticket(db)
    team_id = db.execute("INSERT INTO teams (name) VALUES ('Test team') RETURNING team_id").fetchone()[0]
    technician_id = add_staff(db, "tech@musasaridge.example", "technician", team_id)

    with pytest.raises(errors.CheckViolation, match="resolved_time_matches_status"):
        db.execute(
            "UPDATE tickets SET status = 'Resolved', assignee_id = %s WHERE ticket_id = %s",
            (technician_id, ticket_id),
        )


def test_ticket_must_belong_to_a_real_person(db):
    ticket_id = add_ticket(db)

    with pytest.raises(errors.ForeignKeyViolation):
        db.execute("UPDATE tickets SET requester_id = -1 WHERE ticket_id = %s", (ticket_id,))


def test_two_accounts_cannot_share_an_email(db):
    add_staff(db)

    with pytest.raises(errors.UniqueViolation):
        add_staff(db)


def test_email_must_be_lower_case(db):
    with pytest.raises(errors.CheckViolation):
        add_staff(db, email="Tariro@musasaridge.example")


def test_technician_must_have_a_team(db):
    with pytest.raises(errors.CheckViolation, match="team_matches_role"):
        add_staff(db, role="technician", team_id=None)


def test_comment_must_say_whether_it_is_internal(db):
    ticket_id = add_ticket(db)

    with pytest.raises(errors.NotNullViolation, match="is_internal"):
        db.execute(
            "INSERT INTO ticket_comments (ticket_id, author_id, body)"
            " SELECT ticket_id, requester_id, 'Hello' FROM tickets WHERE ticket_id = %s",
            (ticket_id,),
        )


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE ticket_events SET new_value = 'Closed'",
        "DELETE FROM ticket_events",
        "TRUNCATE ticket_events",
    ],
)
def test_history_cannot_be_changed(db, statement):
    add_event(db)

    with pytest.raises(errors.RaiseException, match="cannot be changed or deleted"):
        db.execute(statement)
