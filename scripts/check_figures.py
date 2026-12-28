"""Prints the dashboard's figures, worked out by SQL, to compare with Power BI.

Run from the project folder:  python -m scripts.check_figures

It connects as the read-only reporting account, exactly as Power BI does.
powerbi/measures.md defines each figure.
"""

import sys
from dataclasses import replace

import psycopg

from app.config import load_database_settings, read_setting
from app.database import connect

# Percentages leave out tickets that are not due yet, because they could still go either way.
RESOLUTION_MET = """round(100.0 * count(*) FILTER (WHERE resolution_result = 'Met')
    / nullif(count(*) FILTER (WHERE resolution_result IN ('Met', 'Missed')), 0), 1)"""
RESPONSE_MET = """round(100.0 * count(*) FILTER (WHERE response_result = 'Met')
    / nullif(count(*) FILTER (WHERE response_result IN ('Met', 'Missed')), 0), 1)"""
REOPEN_RATE = """round(100.0 * count(*) FILTER (WHERE was_reopened)
    / nullif(count(*) FILTER (WHERE was_resolved), 0), 1)"""
# percentile_cont(0.5) is the median: half the tickets took less, half took more.
MEDIAN_HOURS = "round((percentile_cont(0.5) WITHIN GROUP (ORDER BY resolution_hours))::numeric, 2)"

# Page title, column names and the query for each table of figures.
CHECKS = [
    (
        "Page 1: Overview",
        ["Tickets logged", "Open backlog", "Resolution met %", "Response met %", "Median hours",
         "Average hours"],
        f"""
        SELECT count(*), count(*) FILTER (WHERE is_open), {RESOLUTION_MET}, {RESPONSE_MET},
               {MEDIAN_HOURS}, round(avg(resolution_hours)::numeric, 2)
        FROM reporting.tickets
        """,
    ),
    (
        "Page 2: Teams",
        ["Team", "Tickets logged", "Per technician", "Missed deadlines", "Resolution met %",
         "Median hours", "Reopened", "Reopen rate %"],
        f"""
        SELECT team, count(*), round(count(*)::numeric / nullif(max(technicians), 0), 1),
               count(*) FILTER (WHERE resolution_result = 'Missed'), {RESOLUTION_MET},
               {MEDIAN_HOURS}, count(*) FILTER (WHERE was_reopened), {REOPEN_RATE}
        FROM reporting.tickets LEFT JOIN reporting.teams USING (team)
        GROUP BY team ORDER BY count(*) DESC
        """,
    ),
    (
        "Page 3: Problems, by category",
        ["Category", "Tickets logged", "Repeat tickets", "Repeat share %"],
        """
        SELECT category, count(*), count(*) FILTER (WHERE is_repeat),
               round(100.0 * count(*) FILTER (WHERE is_repeat) / count(*), 1)
        FROM reporting.tickets GROUP BY category ORDER BY count(*) DESC, category
        """,
    ),
    (
        "Page 3: Problems, most repeated",
        ["Title", "Department", "Repeat tickets"],
        """
        SELECT title, department, count(*) FROM reporting.tickets WHERE is_repeat
        GROUP BY title, department ORDER BY count(*) DESC, title, department LIMIT 5
        """,
    ),
    (
        "Page 3: Problems, busiest weekdays",
        ["Weekday", "Tickets per working day"],
        """
        SELECT d.weekday, round(count(t.reference)::numeric / count(DISTINCT d.date), 1)
        FROM reporting.dates d LEFT JOIN reporting.tickets t ON t.created_date = d.date
        WHERE d.is_working_day
        GROUP BY d.weekday, d.weekday_number ORDER BY d.weekday_number
        """,
    ),
]


def print_table(title: str, names: list[str], rows: list[tuple]) -> None:
    lines = [names, *[["" if value is None else str(value) for value in row] for row in rows]]
    widths = [max(len(line[number]) for line in lines) for number in range(len(names))]
    print(f"\n{title}")
    for line in lines:
        print("  " + "  ".join(value.ljust(width) for value, width in zip(line, widths)).rstrip())


def can_read_private_data(connection: psycopg.Connection) -> bool:
    """Return True if this account can read any of the app's own tables.

    It looks the tables up in PostgreSQL's catalogue, because an account with no
    access to a schema gets an error for even naming a table inside it.
    """
    return connection.execute(
        """
        SELECT coalesce(bool_or(
            has_schema_privilege(n.oid, 'USAGE') AND has_table_privilege(c.oid, 'SELECT')
        ), false)
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind = 'r'
        """
    ).fetchone()[0]


def main() -> None:
    settings = replace(
        load_database_settings(),
        name=read_setting("DEMO_DB_NAME"),
        user="helpdesk_reader",
        password=read_setting("REPORTING_DB_PASSWORD"),
    )
    with connect(settings) as connection:
        if can_read_private_data(connection):
            sys.exit("Stopped: the reporting account can read the app's private tables, and it should not.")
        as_of = connection.execute("SELECT as_of FROM reporting.snapshot").fetchone()[0]
        print(f"Database: {settings.name}, as {settings.user}, which cannot read the app's private tables.")
        print(f"Figures as of {as_of:%d %B %Y, %H:%M}.")
        for title, names, query in CHECKS:
            print_table(title, names, connection.execute(query).fetchall())


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, psycopg.OperationalError) as error:
        sys.exit(f"Could not check the figures: {error}")
    except psycopg.errors.UndefinedTable:
        sys.exit("The demo database is empty. Run scripts.build_demo_data first.")
