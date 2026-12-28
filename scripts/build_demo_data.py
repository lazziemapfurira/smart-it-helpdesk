"""Empties the demo database and fills it with a year of generated tickets.

Run from the project folder:  python -m scripts.build_demo_data

It only ever touches a database whose name ends in _demo. Running it again
rebuilds exactly the same tickets.
"""

import sys
from dataclasses import replace

import psycopg

from app.config import load_database_settings, read_setting
from app.database import connect
from scripts.add_starter_data import NO_PASSWORD, add_starter_data
from scripts.apply_sql import apply_sql_files
from scripts.generate_tickets import (
    HOLIDAYS_IN_2025,
    REQUESTERS,
    FakeTicket,
    email_of,
    generate_tickets,
)

READER = "helpdesk_reader"


def check_demo_database(name: str) -> None:
    """Refuse to empty anything that is not clearly a demo database."""
    if not name.endswith("_demo"):
        raise RuntimeError(f"Refusing to empty '{name}': its name does not end in _demo.")


def empty_database(connection: psycopg.Connection) -> None:
    # Ask the database itself for its name before deleting anything.
    check_demo_database(connection.execute("SELECT current_database()").fetchone()[0])
    connection.execute("DROP SCHEMA IF EXISTS reporting CASCADE")
    connection.execute("DROP SCHEMA public CASCADE")
    connection.execute("CREATE SCHEMA public")


def save_tickets(connection: psycopg.Connection, tickets: list[FakeTicket]) -> None:
    """Save the tickets with their people, comments and history. The caller commits.

    COPY is PostgreSQL's fast way to load many rows at once.
    """
    for day, name in HOLIDAYS_IN_2025:
        connection.execute(
            "INSERT INTO holidays VALUES (%s, %s) ON CONFLICT (holiday_date) DO NOTHING", (day, name)
        )
    for person in REQUESTERS:
        connection.execute(
            """
            INSERT INTO staff (full_name, email, password_hash, role, department)
            VALUES (%s, %s, %s, 'requester', %s) ON CONFLICT (email) DO NOTHING
            """,
            (person.full_name, email_of(person.email_name), NO_PASSWORD, person.department),
        )

    staff = dict(connection.execute("SELECT email, staff_id FROM staff").fetchall())
    teams = dict(connection.execute("SELECT name, team_id FROM teams").fetchall())
    categories = dict(connection.execute("SELECT name, category_id FROM categories").fetchall())

    with connection.cursor().copy(
        """
        COPY tickets (reference, requester_id, category_id, title, description, impact, urgency,
            status, assignee_id, created_at, updated_at, first_responded_at, resolved_at, closed_at,
            clock_paused_at, priority, team_id, response_due_at, resolution_due_at) FROM STDIN
        """
    ) as copy:
        for t in tickets:
            copy.write_row((
                t.reference, staff[email_of(t.requester)], categories[t.category], t.title,
                f"{t.title}. Reported by {t.department}.", t.impact, t.urgency, t.status,
                staff[email_of(t.assignee)] if t.assignee else None, t.created_at, t.now,
                t.first_responded_at, t.resolved_at, t.closed_at, t.clock_paused_at, t.priority,
                teams[t.team], t.response_due_at, t.resolution_due_at,
            ))

    ticket_ids = dict(connection.execute("SELECT reference, ticket_id FROM tickets").fetchall())
    with connection.cursor().copy(
        "COPY ticket_events (ticket_id, actor_id, event_type, old_value, new_value, created_at) FROM STDIN"
    ) as copy:
        for t in tickets:
            for e in t.events:
                copy.write_row((
                    ticket_ids[t.reference], staff[email_of(e.actor)], e.event_type, e.old_value,
                    e.new_value, e.at,
                ))
    with connection.cursor().copy(
        "COPY ticket_comments (ticket_id, author_id, is_internal, body, created_at) FROM STDIN"
    ) as copy:
        for t in tickets:
            for c in t.comments:
                copy.write_row((ticket_ids[t.reference], staff[email_of(c.author)], False, c.body, c.at))

    # So that a ticket logged in the app afterwards gets the next free number.
    connection.execute(
        """
        INSERT INTO ticket_counters (year, last_number)
        SELECT split_part(reference, '-', 2)::integer, max(split_part(reference, '-', 3)::integer)
        FROM tickets GROUP BY 1
        """
    )


def allow_reader(connection: psycopg.Connection) -> None:
    """Let the reporting account read the reporting views, and nothing else."""
    if not connection.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (READER,)).fetchone():
        raise RuntimeError("Run scripts/create_demo_database.sql first (see docs/commands.md).")
    connection.execute(f"GRANT USAGE ON SCHEMA reporting TO {READER}")
    connection.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA reporting TO {READER}")


def main() -> None:
    name = read_setting("DEMO_DB_NAME")
    check_demo_database(name)
    tickets = generate_tickets()
    # One transaction: if anything fails, the old demo data is still there.
    with connect(replace(load_database_settings(), name=name)) as connection:
        empty_database(connection)
        apply_sql_files(connection)
        add_starter_data(connection)
        save_tickets(connection, tickets)
        allow_reader(connection)

    print(f"Database: {name}")
    print(f"  {len(tickets)} tickets saved, from {tickets[0].reference} to {tickets[-1].reference}")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, psycopg.OperationalError) as error:
        sys.exit(f"Could not build the demo data: {error}")
