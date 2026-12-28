"""The rules for working on a ticket: assigning, changing status and commenting.

Every change locks the ticket first and adds its history row in the same
transaction, so the ticket and its history always agree. The caller commits.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import psycopg

from app.services.accounts import Staff

# Where each status may go next. New is missing on purpose: assigning someone
# is what moves a ticket on from New. Going back from Resolved is a reopening.
NEXT_STATUSES = {
    "New": [],
    "Assigned": ["In progress", "Waiting on user", "Resolved"],
    "In progress": ["Waiting on user", "Resolved"],
    "Waiting on user": ["In progress", "Resolved"],
    "Resolved": ["Closed", "In progress"],
    "Closed": [],
}

LONGEST_COMMENT = 5000

# The same comment from the same person within this time is a double-click.
REPEAT_WINDOW = timedelta(minutes=1)


class ChangeRefused(Exception):
    """The change breaks a rule. The message is written for the person to read."""


@dataclass(frozen=True)
class SupportPerson:
    staff_id: int
    full_name: str
    team_id: int | None  # admins may have no team
    team: str | None


@dataclass(frozen=True)
class LockedTicket:
    ticket_id: int
    requester_id: int
    status: str
    assignee_id: int | None
    assignee: str | None
    team_id: int | None
    team: str | None


def list_support_people(connection: psycopg.Connection) -> list[SupportPerson]:
    """Return everyone a ticket can be assigned to."""
    rows = connection.execute(
        """
        SELECT s.staff_id, s.full_name, t.team_id, t.name
        FROM staff s LEFT JOIN teams t ON t.team_id = s.team_id
        WHERE s.is_active AND s.role IN ('technician', 'admin')
        ORDER BY s.full_name
        """
    ).fetchall()
    return [SupportPerson(*row) for row in rows]


def lock_ticket(connection: psycopg.Connection, ticket_id: int) -> LockedTicket:
    """Read the ticket as it is now, and make other changes to it wait for this one."""
    connection.execute("SELECT 1 FROM tickets WHERE ticket_id = %s FOR UPDATE", (ticket_id,))
    row = connection.execute(
        """
        SELECT t.ticket_id, t.requester_id, t.status, t.assignee_id, s.full_name,
               t.team_id, teams.name
        FROM tickets t
        LEFT JOIN staff s ON s.staff_id = t.assignee_id
        LEFT JOIN teams ON teams.team_id = t.team_id
        WHERE t.ticket_id = %s
        """,
        (ticket_id,),
    ).fetchone()
    return LockedTicket(*row)


def add_event(connection, ticket_id, actor, event_type, now, old_value=None, new_value=None) -> None:
    connection.execute(
        """
        INSERT INTO ticket_events (ticket_id, actor_id, event_type, old_value, new_value, created_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (ticket_id, actor.staff_id, event_type, old_value, new_value, now),
    )


def assign(connection: psycopg.Connection, ticket_id: int, actor: Staff, assignee_id: str) -> None:
    """Give the ticket to a technician or admin. A New ticket becomes Assigned.

    The ticket moves to that person's team, which is how a "Not sure" request
    gets sorted. An admin without a team leaves the ticket where it is.
    """
    people = {str(person.staff_id): person for person in list_support_people(connection)}
    if assignee_id not in people:
        raise ChangeRefused("Choose someone from the support team.")
    person = people[assignee_id]

    ticket = lock_ticket(connection, ticket_id)
    if ticket.status in ("Resolved", "Closed"):
        raise ChangeRefused(f"A {ticket.status.lower()} ticket cannot be reassigned.")
    if ticket.assignee_id == person.staff_id:
        raise ChangeRefused(f"This ticket is already assigned to {person.full_name}.")

    now = datetime.now(UTC)
    new_status = "Assigned" if ticket.status == "New" else ticket.status
    new_team_id = person.team_id or ticket.team_id
    connection.execute(
        """
        UPDATE tickets SET assignee_id = %s, team_id = %s, status = %s, updated_at = %s
        WHERE ticket_id = %s
        """,
        (person.staff_id, new_team_id, new_status, now, ticket_id),
    )
    add_event(connection, ticket_id, actor, "assigned", now, ticket.assignee, person.full_name)
    if new_team_id != ticket.team_id:
        add_event(connection, ticket_id, actor, "team_changed", now, ticket.team, person.team)
    if new_status != ticket.status:
        add_event(connection, ticket_id, actor, "status_changed", now, ticket.status, new_status)


def change_status(
    connection: psycopg.Connection, ticket_id: int, actor: Staff, new_status: str
) -> None:
    ticket = lock_ticket(connection, ticket_id)
    if ticket.status == "New":
        raise ChangeRefused("Assign the ticket before changing its status.")
    if new_status not in NEXT_STATUSES[ticket.status]:
        # Also what someone sees if a colleague changed the ticket first.
        raise ChangeRefused(f"This ticket is {ticket.status}, so it cannot make that change.")

    now = datetime.now(UTC)
    connection.execute(
        """
        UPDATE tickets
        SET status = %(new_status)s,
            updated_at = %(now)s,
            -- Closing keeps the resolved time. Reopening clears it.
            resolved_at = CASE %(new_status)s::text
                WHEN 'Resolved' THEN %(now)s::timestamptz
                WHEN 'Closed' THEN resolved_at
            END,
            closed_at = CASE WHEN %(new_status)s::text = 'Closed' THEN %(now)s::timestamptz END
        WHERE ticket_id = %(ticket_id)s
        """,
        {"new_status": new_status, "now": now, "ticket_id": ticket_id},
    )
    add_event(connection, ticket_id, actor, "status_changed", now, ticket.status, new_status)


def add_comment(
    connection: psycopg.Connection, ticket_id: int, actor: Staff, body: str, is_internal: bool
) -> None:
    """Add a public reply or an internal note. Expects text that is already tidied."""
    if is_internal and not actor.is_support:
        raise ChangeRefused("Only the support team can add internal notes.")
    if not body:
        raise ChangeRefused("Write something before sending.")
    if len(body) > LONGEST_COMMENT:
        raise ChangeRefused(f"Keep it to {LONGEST_COMMENT} characters or fewer.")

    ticket = lock_ticket(connection, ticket_id)
    if ticket.status == "Closed":
        raise ChangeRefused("This ticket is closed, so nothing can be added.")

    now = datetime.now(UTC)
    repeated = connection.execute(
        """
        SELECT 1 FROM ticket_comments
        WHERE ticket_id = %s AND author_id = %s AND is_internal = %s AND body = %s
          AND created_at > %s
        """,
        (ticket_id, actor.staff_id, is_internal, body, now - REPEAT_WINDOW),
    ).fetchone()
    if repeated:
        return

    connection.execute(
        """
        INSERT INTO ticket_comments (ticket_id, author_id, is_internal, body, created_at)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (ticket_id, actor.staff_id, is_internal, body, now),
    )
    # The first response is the first public reply from support to someone else.
    is_response = actor.is_support and not is_internal and actor.staff_id != ticket.requester_id
    connection.execute(
        """
        UPDATE tickets
        SET updated_at = %s,
            first_responded_at = CASE WHEN %s THEN coalesce(first_responded_at, %s)
                                      ELSE first_responded_at END
        WHERE ticket_id = %s
        """,
        (now, is_response, now, ticket_id),
    )
    # The history says that a note was added, not what it says.
    add_event(connection, ticket_id, actor, "internal_note_added" if is_internal else "replied", now)
