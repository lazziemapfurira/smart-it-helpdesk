"""Emails an alert for each ticket that is due soon or overdue, once per deadline.

Run from the project folder:  python -m scripts.check_overdue

Add --preview to list the alerts without sending or recording anything.
Every email goes to EMAIL_OVERRIDE_TO, whoever it is meant for.
"""

import smtplib
import sys
from datetime import UTC, datetime

import psycopg

from app.config import load_database_settings
from app.database import connect
from app.services.alerts import find_alerts, send_alert
from app.services.mail import Mailbox, load_mail_settings


def check_overdue(connection: psycopg.Connection, now: datetime, preview: bool = False) -> bool:
    """Send what is due and print what happened. Return False if anything failed."""
    alerts = find_alerts(connection, now)
    if not alerts:
        print("No new alerts.")
        return True
    if preview:
        for alert in alerts:
            print(f"Would send: {alert.subject}, meant for {alert.meant_for}")
        return True

    all_sent = True
    with Mailbox(load_mail_settings()) as mailbox:
        for alert in alerts:
            try:
                if send_alert(connection, alert, mailbox.send):
                    print(f"Sent: {alert.subject}")
            except (smtplib.SMTPException, OSError) as error:
                all_sent = False
                print(f"Not sent, will try again next time: {alert.subject} ({type(error).__name__})")
    return all_sent


def main() -> None:
    preview = "--preview" in sys.argv[1:]
    try:
        with connect(load_database_settings()) as connection:
            connection.autocommit = True  # so each alert is saved as soon as it is sent
            all_sent = check_overdue(connection, datetime.now(UTC), preview)
    except smtplib.SMTPAuthenticationError:
        sys.exit("Gmail refused the login. Check GMAIL_ADDRESS and GMAIL_APP_PASSWORD in .env.")
    except (smtplib.SMTPException, OSError, RuntimeError, psycopg.OperationalError) as error:
        sys.exit(f"The check failed: {error}")
    if not all_sent:
        sys.exit(1)


if __name__ == "__main__":
    main()
