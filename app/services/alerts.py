"""Finds tickets that are due soon or overdue, and sends each alert once."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

import psycopg

from app.services.deadlines import Deadline, harare_time, load_holidays, working_time_between

DUE_SOON = "Due soon"
OVERDUE = "Overdue"

# "Due soon" starts when this share of the target's working time is left.
DUE_SOON_SHARE = 1 / 4

APP_ADDRESS = "http://127.0.0.1:8000"


@dataclass(frozen=True)
class Alert:
    ticket_id: int
    reference: str
    title: str
    priority: str
    status: str
    deadline: str
    alert_type: str
    due_at: datetime
    meant_for: str

    @property
    def subject(self) -> str:
        return f"{self.alert_type}: {self.reference} ({self.priority}), {self.deadline.lower()}"

    @property
    def body(self) -> str:
        verb = "was" if self.alert_type == OVERDUE else "is"
        return (
            f"{self.deadline} for {self.reference} {verb} due on {harare_time(self.due_at)}.\n\n"
            f"Title: {self.title}\n"
            f"Priority: {self.priority}\n"
            f"Status: {self.status}\n"
            f"Meant for: {self.meant_for}\n\n"
            f"Open the ticket: {APP_ADDRESS}/tickets/{self.reference}\n"
        )


def which_alert(
    deadline: Deadline, target_hours: int | None, now: datetime, holidays: set
) -> str | None:
    """Return Overdue, Due soon or None for one deadline at this moment."""
    if deadline.due_at is None or deadline.done_at:
        return None
    state = deadline.state(now)
    if state == "Overdue":
        return OVERDUE
    if state == "Paused" or target_hours is None:
        return None
    time_left = working_time_between(now, deadline.due_at, holidays)
    return DUE_SOON if time_left <= timedelta(hours=target_hours) * DUE_SOON_SHARE else None


def find_recipients(connection: psycopg.Connection, ticket_id: int) -> str:
    """Return the assignee, or the ticket's team if nobody is assigned, or else the admins."""
    rows = connection.execute(
        """
        SELECT s.full_name, s.email,
               CASE WHEN s.staff_id = t.assignee_id THEN 1
                    WHEN s.team_id = t.team_id THEN 2
                    ELSE 3 END AS choice
        FROM tickets t
        JOIN staff s ON s.staff_id = t.assignee_id OR s.team_id = t.team_id OR s.role = 'admin'
        WHERE t.ticket_id = %s AND s.is_active
        ORDER BY choice, s.full_name
        """,
        (ticket_id,),
    ).fetchall()
    # Keep only the best choice available.
    return ", ".join(f"{name} <{email}>" for name, email, choice in rows if choice == rows[0][2])


def find_alerts(connection: psycopg.Connection, now: datetime) -> list[Alert]:
    """Return the alerts that should go out now and have not been sent, most urgent first."""
    holidays = load_holidays(connection)
    already_sent = set(
        connection.execute(
            "SELECT ticket_id, deadline, alert_type, due_at FROM alerts_sent"
        ).fetchall()
    )
    tickets = connection.execute(
        """
        SELECT t.ticket_id, t.reference, t.title, t.priority, t.status,
               t.response_due_at, t.first_responded_at, target.response_hours,
               t.resolution_due_at, t.clock_paused_at, target.resolution_hours
        FROM tickets t LEFT JOIN sla_targets target ON target.priority = t.priority
        WHERE t.status NOT IN ('Resolved', 'Closed')
        ORDER BY t.priority, t.created_at
        """
    ).fetchall()

    alerts = []
    for row in tickets:
        ticket_id, reference, title, priority, status = row[:5]
        response_due, responded_at, response_hours = row[5:8]
        resolution_due, paused_at, resolution_hours = row[8:]

        for deadline, hours in (
            (Deadline("First response", response_due, responded_at), response_hours),
            (Deadline("Resolution", resolution_due, None, paused_at), resolution_hours),
        ):
            alert_type = which_alert(deadline, hours, now, holidays)
            key = (ticket_id, deadline.name, alert_type, deadline.due_at)
            if alert_type and key not in already_sent:
                alerts.append(
                    Alert(
                        ticket_id, reference, title, priority, status, deadline.name, alert_type,
                        deadline.due_at, find_recipients(connection, ticket_id),
                    )
                )
    return alerts


def send_alert(
    connection: psycopg.Connection, alert: Alert, send: Callable[[str, str], None]
) -> bool:
    """Send one alert and record it. Return False if another run got there first.

    The record is written first and kept only if the email goes out. If sending
    fails, the record is undone, so the next run tries again.
    """
    with connection.transaction():
        recorded = connection.execute(
            """
            INSERT INTO alerts_sent (ticket_id, deadline, alert_type, due_at)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT ON CONSTRAINT each_alert_is_sent_once DO NOTHING
            """,
            (alert.ticket_id, alert.deadline, alert.alert_type, alert.due_at),
        ).rowcount
        if not recorded:
            return False
        send(alert.subject, alert.body)
    return True
