"""Works out a ticket's priority, and which team should receive it."""

import psycopg

PRIORITIES = ["P1", "P2", "P3", "P4"]

# The priority table from the roadmap: impact down the side, urgency across the top.
PRIORITY_TABLE = {
    "Whole company": {"High": "P1", "Medium": "P2", "Low": "P3"},
    "One department": {"High": "P2", "Medium": "P3", "Low": "P3"},
    "One person": {"High": "P3", "Medium": "P3", "Low": "P4"},
}


def work_out_priority(impact: str, urgency: str) -> str:
    return PRIORITY_TABLE[impact][urgency]


def find_team(connection: psycopg.Connection, category_id: int) -> int | None:
    """Return the team for a category, or None if nobody has added a rule for it.

    A ticket without a team is still saved and shown in the queue, because
    losing someone's request would be worse than sorting it by hand.
    """
    row = connection.execute(
        "SELECT team_id FROM routing_rules WHERE category_id = %s", (category_id,)
    ).fetchone()
    return row[0] if row else None
