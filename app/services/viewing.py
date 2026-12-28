"""Decides who may see a ticket, and which parts of it they may see.

Support staff see every ticket in full. Everyone else sees only tickets they
sent, without internal notes. The SQL applies these rules, so hidden rows
never leave the database.
"""

import re
from dataclasses import dataclass
from datetime import datetime

import psycopg

from app.services.accounts import Staff
from app.services.deadlines import Deadline

# How each kind of history row reads on the page.
EVENT_LABELS = {
    "created": "Request sent",
    "assigned": "Assigned",
    "status_changed": "Status changed",
    "priority_set": "Priority set",
    "team_changed": "Team changed",
    "response_due_changed": "First response due time changed",
    "resolution_due_changed": "Resolution due time changed",
    "replied": "Reply added",
    "internal_note_added": "Internal note added",
}

# Requesters see only these kinds. Anything not listed stays hidden from them,
# so a new kind of event cannot reveal an internal note by accident.
EVENTS_FOR_REQUESTERS = [
    "created", "assigned", "status_changed", "priority_set", "team_changed",
    "response_due_changed", "resolution_due_changed", "replied",
]


@dataclass(frozen=True)
class Ticket:
    ticket_id: int
    reference: str
    title: str
    description: str
    requester: str
    department: str
    category: str
    impact: str
    urgency: str
    priority: str | None  # empty only on tickets closed before Phase 2
    team: str | None
    status: str
    assignee_id: int | None
    assignee: str | None
    created_at: datetime
    response_due_at: datetime | None
    resolution_due_at: datetime | None
    first_responded_at: datetime | None
    resolved_at: datetime | None
    clock_paused_at: datetime | None

    @property
    def deadlines(self) -> list[Deadline]:
        return [
            Deadline("First response", self.response_due_at, self.first_responded_at),
            Deadline("Resolution", self.resolution_due_at, self.resolved_at, self.clock_paused_at),
        ]


@dataclass(frozen=True)
class Comment:
    author: str
    is_internal: bool
    body: str
    created_at: datetime


@dataclass(frozen=True)
class Event:
    actor: str | None  # None means the system did it
    event_type: str
    old_value: str | None
    new_value: str | None
    created_at: datetime

    @property
    def label(self) -> str:
        return EVENT_LABELS.get(self.event_type, self.event_type)


@dataclass(frozen=True)
class OwnTicket:
    reference: str
    title: str
    category: str
    status: str
    created_at: datetime


def find_ticket(connection: psycopg.Connection, reference: str, viewer: Staff) -> Ticket | None:
    """Return the ticket, or None if it does not exist or this person may not see it."""
    if not re.fullmatch(r"HD-[0-9]{4}-[0-9]{5,}", reference):
        return None
    row = connection.execute(
        """
        SELECT t.ticket_id, t.reference, t.title, t.description, requester.full_name,
               requester.department, c.name, t.impact, t.urgency, t.priority,
               teams.name, t.status, t.assignee_id, assignee.full_name, t.created_at,
               t.response_due_at, t.resolution_due_at, t.first_responded_at, t.resolved_at,
               t.clock_paused_at
        FROM tickets t
        JOIN staff requester ON requester.staff_id = t.requester_id
        JOIN categories c ON c.category_id = t.category_id
        LEFT JOIN staff assignee ON assignee.staff_id = t.assignee_id
        LEFT JOIN teams ON teams.team_id = t.team_id
        WHERE t.reference = %s AND (%s OR t.requester_id = %s)
        """,
        (reference, viewer.is_support, viewer.staff_id),
    ).fetchone()
    return Ticket(*row) if row else None


def list_comments(connection: psycopg.Connection, ticket: Ticket, viewer: Staff) -> list[Comment]:
    """Return the conversation, oldest first. Expects a ticket from find_ticket."""
    rows = connection.execute(
        """
        SELECT s.full_name, c.is_internal, c.body, c.created_at
        FROM ticket_comments c JOIN staff s ON s.staff_id = c.author_id
        WHERE c.ticket_id = %s AND (%s OR NOT c.is_internal)
        ORDER BY c.comment_id
        """,
        (ticket.ticket_id, viewer.is_support),
    ).fetchall()
    return [Comment(*row) for row in rows]


def list_events(connection: psycopg.Connection, ticket: Ticket, viewer: Staff) -> list[Event]:
    """Return the history, oldest first. Expects a ticket from find_ticket."""
    rows = connection.execute(
        """
        SELECT s.full_name, e.event_type, e.old_value, e.new_value, e.created_at
        FROM ticket_events e LEFT JOIN staff s ON s.staff_id = e.actor_id
        WHERE e.ticket_id = %s AND (%s OR e.event_type = ANY(%s))
        ORDER BY e.event_id
        """,
        (ticket.ticket_id, viewer.is_support, EVENTS_FOR_REQUESTERS),
    ).fetchall()
    return [Event(*row) for row in rows]


def list_own_tickets(connection: psycopg.Connection, viewer: Staff) -> list[OwnTicket]:
    """Return the tickets this person sent, newest first."""
    rows = connection.execute(
        """
        SELECT t.reference, t.title, c.name, t.status, t.created_at
        FROM tickets t JOIN categories c ON c.category_id = t.category_id
        WHERE t.requester_id = %s
        ORDER BY t.created_at DESC, t.ticket_id DESC
        """,
        (viewer.staff_id,),
    ).fetchall()
    return [OwnTicket(*row) for row in rows]
