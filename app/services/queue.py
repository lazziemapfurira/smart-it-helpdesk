"""Finds the tickets a technician asks for, using the queue's search and filters."""

from dataclasses import dataclass
from datetime import datetime

import psycopg

from app.services.deadlines import Deadline
from app.services.routing import PRIORITIES

# These must match the CHECK rule on the tickets table.
STATUSES = ["New", "Assigned", "In progress", "Waiting on user", "Resolved", "Closed"]

OPEN = "open"  # everything not yet resolved or closed
ALL = "all"
ANYONE = "anyone"
NOBODY = "nobody"
ME = "me"

MOST_SHOWN = 100


@dataclass(frozen=True)
class Filters:
    search: str = ""
    status: str = OPEN
    category_id: str = ""  # text, because that is what a web address holds
    assigned: str = ANYONE
    priority: str = ""
    team_id: str = ""


@dataclass(frozen=True)
class QueueRow:
    reference: str
    title: str
    requester: str
    department: str
    category: str
    priority: str | None
    team: str | None
    status: str
    assignee: str | None
    response_due_at: datetime | None
    resolution_due_at: datetime | None
    first_responded_at: datetime | None
    clock_paused_at: datetime | None

    @property
    def next_deadline(self) -> Deadline | None:
        """The first response until someone replies, then the resolution."""
        if self.status in ("Resolved", "Closed"):
            return None
        if self.response_due_at and not self.first_responded_at:
            return Deadline("First response", self.response_due_at, None)
        if self.resolution_due_at:
            return Deadline("Resolution", self.resolution_due_at, None, self.clock_paused_at)
        return None


def list_teams(connection: psycopg.Connection) -> list[tuple[int, str]]:
    return connection.execute("SELECT team_id, name FROM teams ORDER BY name").fetchall()


def clean_filters(
    filters: Filters, categories: list[tuple[int, str]], teams: list[tuple[int, str]]
) -> Filters:
    """Swap any value the page does not offer for the normal one."""
    category_ids = {str(category_id) for category_id, _ in categories}
    team_ids = {str(team_id) for team_id, _ in teams}
    return Filters(
        search=filters.search.replace("\x00", "").strip(),
        status=filters.status if filters.status in [OPEN, ALL, *STATUSES] else OPEN,
        category_id=filters.category_id if filters.category_id in category_ids else "",
        assigned=filters.assigned if filters.assigned in [ANYONE, NOBODY, ME] else ANYONE,
        priority=filters.priority if filters.priority in PRIORITIES else "",
        team_id=filters.team_id if filters.team_id in team_ids else "",
    )


def find_tickets(
    connection: psycopg.Connection, filters: Filters, staff_id: int
) -> tuple[list[QueueRow], int]:
    """Return the most urgent matching tickets, and how many match in total.

    Expects cleaned filters. Each line of the WHERE switches itself off when
    its filter is not in use, so the SQL is always the same and only the
    values change.
    """
    rows = connection.execute(
        """
        SELECT t.reference, t.title, requester.full_name, requester.department,
               c.name, t.priority, teams.name, t.status, assignee.full_name,
               t.response_due_at, t.resolution_due_at, t.first_responded_at,
               t.clock_paused_at,
               count(*) OVER () AS total  -- counted before LIMIT cuts the list
        FROM tickets t
        JOIN staff requester ON requester.staff_id = t.requester_id
        JOIN categories c ON c.category_id = t.category_id
        LEFT JOIN staff assignee ON assignee.staff_id = t.assignee_id
        LEFT JOIN teams ON teams.team_id = t.team_id
        WHERE (%(status)s::text = 'all'
               OR (%(status)s::text = 'open' AND t.status NOT IN ('Resolved', 'Closed'))
               OR t.status = %(status)s::text)
          AND (%(category_id)s::integer IS NULL OR t.category_id = %(category_id)s::integer)
          AND (%(priority)s::text = '' OR t.priority = %(priority)s::text)
          AND (%(team_id)s::integer IS NULL OR t.team_id = %(team_id)s::integer)
          AND (%(assigned)s::text = 'anyone'
               OR (%(assigned)s::text = 'nobody' AND t.assignee_id IS NULL)
               OR (%(assigned)s::text = 'me' AND t.assignee_id = %(staff_id)s))
          -- strpos looks for the exact text, so typing %% or _ is not a wildcard.
          AND (strpos(lower(t.reference), lower(%(search)s::text)) > 0
               OR strpos(lower(t.title), lower(%(search)s::text)) > 0
               OR strpos(lower(requester.full_name), lower(%(search)s::text)) > 0)
        ORDER BY t.priority NULLS LAST, t.created_at, t.ticket_id  -- P1 first, then oldest
        LIMIT %(most_shown)s
        """,
        {
            "status": filters.status,
            "category_id": int(filters.category_id) if filters.category_id else None,
            "priority": filters.priority,
            "team_id": int(filters.team_id) if filters.team_id else None,
            "assigned": filters.assigned,
            "staff_id": staff_id,
            "search": filters.search,
            "most_shown": MOST_SHOWN,
        },
    ).fetchall()
    total = rows[0][-1] if rows else 0
    return [QueueRow(*row[:-1]) for row in rows], total
