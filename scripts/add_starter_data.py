"""Adds the fictional teams, categories, staff and rules the helpdesk needs to start.

Run from the project folder:  python -m scripts.add_starter_data

It is safe to run again: anything already there is left as it is.
"""

import psycopg

from app.config import load_database_settings
from app.database import connect

TEAMS = ["Service Desk", "Infrastructure", "Applications", "Security and Access"]

# In the order shown on the request form.
CATEGORIES = [
    "Hardware",
    "Printing",
    "Network",
    "Software",
    "Email",
    "Access and accounts",
    "Security",
    "Other",
    "Not sure",
]

# Which team first receives each category.
ROUTING_RULES = {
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

# (priority, working hours to first response, working hours to resolution)
SLA_TARGETS = [("P1", 1, 4), ("P2", 2, 9), ("P3", 4, 27), ("P4", 9, 45)]

# Zimbabwe's public holidays that fall on weekdays. When one falls on a Sunday,
# the Monday is taken instead. The dates come from unofficial calendars, and the
# government can declare extra days. Add 2028 before the end of 2027.
HOLIDAYS = [
    ("2026-01-01", "New Year's Day"),
    ("2026-04-03", "Good Friday"),
    ("2026-04-06", "Easter Monday"),
    ("2026-05-01", "Workers' Day"),
    ("2026-05-25", "Africa Day"),
    ("2026-08-10", "Heroes' Day"),
    ("2026-08-11", "Defence Forces Day"),
    ("2026-09-15", "Munhumutapa Day"),
    ("2026-12-22", "Unity Day"),
    ("2026-12-25", "Christmas Day"),
    ("2027-01-01", "New Year's Day"),
    ("2027-02-22", "National Youth Day (observed)"),
    ("2027-03-26", "Good Friday"),
    ("2027-03-29", "Easter Monday"),
    ("2027-04-19", "Independence Day (observed)"),
    ("2027-05-25", "Africa Day"),
    ("2027-08-09", "Heroes' Day"),
    ("2027-08-10", "Defence Forces Day"),
    ("2027-09-15", "Munhumutapa Day"),
    ("2027-12-22", "Unity Day"),
    ("2027-12-27", "Boxing Day (observed)"),
]

# Every person here is made up. Addresses ending in .example can never be real.
# (full name, email name, role, department, support team)
STAFF = [
    ("Farai Demo", "farai.demo", "admin", "IT", None),
    ("Tariro Sample", "tariro.sample", "technician", "IT", "Service Desk"),
    ("Blessing Sample", "blessing.sample", "technician", "IT", "Service Desk"),
    ("Kudzai Sample", "kudzai.sample", "technician", "IT", "Infrastructure"),
    ("Nomsa Sample", "nomsa.sample", "technician", "IT", "Applications"),
    ("Simba Sample", "simba.sample", "technician", "IT", "Security and Access"),
    ("Rudo Example", "rudo.example", "requester", "Sales", None),
    ("Tino Example", "tino.example", "requester", "Sales", None),
    ("Chipo Example", "chipo.example", "requester", "Finance", None),
    ("Themba Example", "themba.example", "requester", "Warehouse", None),
    ("Ruva Example", "ruva.example", "requester", "Transport", None),
    ("Tawanda Example", "tawanda.example", "requester", "Human Resources", None),
]

EMAIL_DOMAIN = "musasaridge.example"

# Not a valid password hash, so nobody can log in until a password is set.
NO_PASSWORD = "!"


def add_starter_data(connection: psycopg.Connection) -> dict[str, int]:
    """Add whatever is missing and return how many rows were added. The caller commits."""
    added = {"teams": 0, "categories": 0, "routing rules": 0, "targets": 0, "holidays": 0, "staff": 0}

    for name in TEAMS:
        added["teams"] += connection.execute(
            "INSERT INTO teams (name) VALUES (%s) ON CONFLICT (name) DO NOTHING",
            (name,),
        ).rowcount

    for sort_order, name in enumerate(CATEGORIES, start=1):
        added["categories"] += connection.execute(
            "INSERT INTO categories (name, sort_order) VALUES (%s, %s) ON CONFLICT (name) DO NOTHING",
            (name, sort_order),
        ).rowcount

    for category, team in ROUTING_RULES.items():
        added["routing rules"] += connection.execute(
            """
            INSERT INTO routing_rules (category_id, team_id)
            SELECT c.category_id, t.team_id FROM categories c CROSS JOIN teams t
            WHERE c.name = %s AND t.name = %s
            ON CONFLICT (category_id) DO NOTHING
            """,
            (category, team),
        ).rowcount

    for priority, response_hours, resolution_hours in SLA_TARGETS:
        added["targets"] += connection.execute(
            """
            INSERT INTO sla_targets (priority, response_hours, resolution_hours)
            VALUES (%s, %s, %s) ON CONFLICT (priority) DO NOTHING
            """,
            (priority, response_hours, resolution_hours),
        ).rowcount

    for holiday_date, name in HOLIDAYS:
        added["holidays"] += connection.execute(
            """
            INSERT INTO holidays (holiday_date, name) VALUES (%s, %s)
            ON CONFLICT (holiday_date) DO NOTHING
            """,
            (holiday_date, name),
        ).rowcount

    for full_name, email_name, role, department, team in STAFF:
        added["staff"] += connection.execute(
            """
            INSERT INTO staff (full_name, email, password_hash, role, department, team_id)
            VALUES (%s, %s, %s, %s, %s, (SELECT team_id FROM teams WHERE name = %s))
            ON CONFLICT (email) DO NOTHING
            """,
            (full_name, f"{email_name}@{EMAIL_DOMAIN}", NO_PASSWORD, role, department, team),
        ).rowcount

    return added


def main() -> None:
    settings = load_database_settings()
    with connect(settings) as connection:
        added = add_starter_data(connection)

    print(f"Database: {settings.name}")
    for table, count in added.items():
        print(f"  {table}: {count} added")


if __name__ == "__main__":
    main()
