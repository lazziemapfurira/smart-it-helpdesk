"""Gives open tickets logged before Phase 2 a priority and a team.

Run from the project folder:  python -m scripts.route_old_tickets

It is safe to run again: tickets that already have a priority are left alone.
Closed and resolved tickets are left as they were.
"""

import psycopg

from app.config import load_database_settings
from app.database import connect
from app.services.routing import find_team, work_out_priority


def add_system_event(connection, ticket_id: int, event_type: str, new_value: str) -> None:
    # No actor_id, because the system did this and not a person.
    connection.execute(
        "INSERT INTO ticket_events (ticket_id, event_type, new_value) VALUES (%s, %s, %s)",
        (ticket_id, event_type, new_value),
    )


def route_old_tickets(connection: psycopg.Connection) -> list[str]:
    """Route each ticket, record it in the history and return the references. The caller commits."""
    tickets = connection.execute(
        """
        SELECT ticket_id, reference, category_id, impact, urgency, team_id
        FROM tickets
        WHERE priority IS NULL AND status NOT IN ('Resolved', 'Closed')
        ORDER BY ticket_id
        FOR UPDATE
        """
    ).fetchall()

    for ticket_id, _, category_id, impact, urgency, old_team_id in tickets:
        priority = work_out_priority(impact, urgency)
        # Keep the team if someone has already moved the ticket to one.
        team_id = old_team_id or find_team(connection, category_id)
        connection.execute(
            "UPDATE tickets SET priority = %s, team_id = %s, updated_at = now() WHERE ticket_id = %s",
            (priority, team_id, ticket_id),
        )
        add_system_event(connection, ticket_id, "priority_set", priority)
        if team_id != old_team_id:
            team = connection.execute(
                "SELECT name FROM teams WHERE team_id = %s", (team_id,)
            ).fetchone()[0]
            add_system_event(connection, ticket_id, "team_changed", team)

    return [reference for _, reference, *_ in tickets]


def main() -> None:
    settings = load_database_settings()
    with connect(settings) as connection:
        references = route_old_tickets(connection)

    print(f"Database: {settings.name}")
    for reference in references:
        print(f"  Routed {reference}")
    if not references:
        print("  No old tickets to route.")


if __name__ == "__main__":
    main()
