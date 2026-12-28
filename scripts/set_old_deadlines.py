"""Gives open tickets their due times if they were logged before deadlines existed.

Run from the project folder:  python -m scripts.set_old_deadlines

Due times count from when each ticket was logged, so some may already be overdue.
It is safe to run again: tickets that already have due times are left alone.
"""

import psycopg

from app.config import load_database_settings
from app.database import connect
from app.services.deadlines import harare_time, work_out_deadlines
from scripts.route_old_tickets import add_system_event


def set_old_deadlines(connection: psycopg.Connection) -> list[str]:
    """Set the due times, record them in the history and return the references. The caller commits."""
    tickets = connection.execute(
        """
        SELECT ticket_id, reference, priority, created_at
        FROM tickets
        WHERE priority IS NOT NULL AND resolution_due_at IS NULL
          AND status NOT IN ('Resolved', 'Closed')
        ORDER BY ticket_id
        FOR UPDATE
        """
    ).fetchall()

    changed = []
    for ticket_id, reference, priority, created_at in tickets:
        response_due, resolution_due = work_out_deadlines(connection, priority, created_at)
        if resolution_due is None:
            continue
        connection.execute(
            """
            UPDATE tickets SET response_due_at = %s, resolution_due_at = %s, updated_at = now()
            WHERE ticket_id = %s
            """,
            (response_due, resolution_due, ticket_id),
        )
        add_system_event(connection, ticket_id, "response_due_changed", harare_time(response_due))
        add_system_event(connection, ticket_id, "resolution_due_changed", harare_time(resolution_due))
        changed.append(reference)
    return changed


def main() -> None:
    settings = load_database_settings()
    with connect(settings) as connection:
        references = set_old_deadlines(connection)

    print(f"Database: {settings.name}")
    for reference in references:
        print(f"  Set due times for {reference}")
    if not references:
        print("  No old tickets need due times.")


if __name__ == "__main__":
    main()
