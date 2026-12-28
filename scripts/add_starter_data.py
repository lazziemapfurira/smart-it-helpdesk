"""Adds the fictional teams, categories and staff the helpdesk needs to start.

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
    added = {"teams": 0, "categories": 0, "staff": 0}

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
