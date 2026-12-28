"""The rules for logging a ticket: checking the form, numbering and saving."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import psycopg

from app.services.deadlines import work_out_deadlines
from app.services.routing import find_team, work_out_priority

# These must match the CHECK rules on the tickets table.
IMPACTS = ["One person", "One department", "Whole company"]
URGENCIES = ["Low", "Medium", "High"]

LONGEST_TITLE = 120
LONGEST_DESCRIPTION = 5000

# The same request from the same person within this time is an accidental repeat.
REPEAT_WINDOW = timedelta(minutes=1)


@dataclass(frozen=True)
class NewTicket:
    """What the requester typed and chose, before or after checking."""

    title: str = ""
    description: str = ""
    category_id: str = ""  # text, because that is what a form sends
    impact: str = ""
    urgency: str = ""


def list_categories(connection: psycopg.Connection) -> list[tuple[int, str]]:
    return connection.execute(
        "SELECT category_id, name FROM categories ORDER BY sort_order"
    ).fetchall()


def tidy_text(text: str) -> str:
    """Trim the ends, use one kind of line break, and drop a character PostgreSQL refuses."""
    return text.replace("\x00", "").replace("\r\n", "\n").strip()


def find_problems(ticket: NewTicket, categories: list[tuple[int, str]]) -> dict[str, str]:
    """Return a message for each field that needs fixing. Empty means all is well."""
    problems = {}

    if not ticket.title:
        problems["title"] = "Enter a short title."
    elif len(ticket.title) > LONGEST_TITLE:
        problems["title"] = f"Keep the title to {LONGEST_TITLE} characters or fewer."

    if not ticket.description:
        problems["description"] = "Describe the problem."
    elif len(ticket.description) > LONGEST_DESCRIPTION:
        problems["description"] = (
            f"Keep the description to {LONGEST_DESCRIPTION} characters or fewer."
        )

    # The page only offers valid choices, but anyone can send a form by hand.
    if ticket.category_id not in {str(category_id) for category_id, _ in categories}:
        problems["category_id"] = "Choose a category. Pick Not sure if none fits."
    if ticket.impact not in IMPACTS:
        problems["impact"] = "Choose who is affected."
    if ticket.urgency not in URGENCIES:
        problems["urgency"] = "Choose how badly work is blocked."

    return problems


def next_reference(connection: psycopg.Connection, created_at: datetime) -> str:
    """Take the next number for the year in Harare, such as HD-2027-00001.

    Adding one locks that year's row until the caller commits. A second person
    submitting at the same moment waits, then gets the number after it. If the
    first ticket fails to save, its number is given back.
    """
    year, number = connection.execute(
        """
        INSERT INTO ticket_counters (year, last_number)
        VALUES (extract(year FROM %s::timestamptz AT TIME ZONE 'Africa/Harare')::integer, 1)
        ON CONFLICT (year) DO UPDATE SET last_number = ticket_counters.last_number + 1
        RETURNING year, last_number
        """,
        (created_at,),
    ).fetchone()
    return f"HD-{year}-{number:05d}"


def find_repeat(
    connection: psycopg.Connection, requester_id: int, ticket: NewTicket, now: datetime
) -> str | None:
    """Return the reference if this person has only just sent the same request."""
    # Lock this person's row until the caller commits. The second half of a
    # double-click waits here, so it can then see the ticket the first half saved.
    connection.execute("SELECT 1 FROM staff WHERE staff_id = %s FOR UPDATE", (requester_id,))
    row = connection.execute(
        """
        SELECT reference FROM tickets
        WHERE requester_id = %s AND category_id = %s AND title = %s AND description = %s
          AND impact = %s AND urgency = %s AND created_at > %s
        ORDER BY ticket_id LIMIT 1
        """,
        (
            requester_id, int(ticket.category_id), ticket.title, ticket.description,
            ticket.impact, ticket.urgency, now - REPEAT_WINDOW,
        ),
    ).fetchone()
    return row[0] if row else None


def create_ticket(connection: psycopg.Connection, requester_id: int, ticket: NewTicket) -> str:
    """Save a checked ticket with its first history row, and return its reference.

    The system sets the priority, team and due times, so the requester never picks them.
    An accidental repeat gets the first ticket's reference instead of a second ticket.
    The caller commits, so the number, ticket and history are saved together or not at all.
    """
    created_at = datetime.now(UTC)
    if repeat := find_repeat(connection, requester_id, ticket, created_at):
        return repeat

    reference = next_reference(connection, created_at)
    priority = work_out_priority(ticket.impact, ticket.urgency)
    response_due, resolution_due = work_out_deadlines(connection, priority, created_at)

    ticket_id, status = connection.execute(
        """
        INSERT INTO tickets
            (reference, requester_id, category_id, title, description,
             impact, urgency, priority, team_id,
             response_due_at, resolution_due_at, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING ticket_id, status
        """,
        (
            reference, requester_id, int(ticket.category_id), ticket.title, ticket.description,
            ticket.impact, ticket.urgency, priority, find_team(connection, int(ticket.category_id)),
            response_due, resolution_due, created_at, created_at,
        ),
    ).fetchone()

    connection.execute(
        """
        INSERT INTO ticket_events (ticket_id, actor_id, event_type, new_value, created_at)
        VALUES (%s, %s, 'created', %s, %s)
        """,
        (ticket_id, requester_id, status, created_at),
    )
    return reference
