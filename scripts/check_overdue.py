"""Emails an alert for each ticket that is due soon or overdue, once per deadline.

Run from the project folder:  python -m scripts.check_overdue

Add --preview to list the alerts without sending or recording anything.
Add --log to write to logs/check_overdue.log, as the scheduled task does.
Every email goes to EMAIL_OVERRIDE_TO, whoever it is meant for.
"""

import logging
import smtplib
import sys
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler

import psycopg

from app.config import PROJECT_FOLDER, load_database_settings
from app.database import connect
from app.services.alerts import find_alerts, send_alert
from app.services.deadlines import harare_time
from app.services.mail import Mailbox, load_mail_settings

LOG_FILE = PROJECT_FOLDER / "logs" / "check_overdue.log"

logger = logging.getLogger("check_overdue")
logger.setLevel(logging.INFO)


class HarareTimeFormatter(logging.Formatter):
    def formatTime(self, record, datefmt=None):  # the name that logging expects
        return harare_time(datetime.fromtimestamp(record.created, UTC))


def start_logging(to_file: bool) -> logging.Handler:
    """Send messages to the log file or to the terminal."""
    if to_file:
        LOG_FILE.parent.mkdir(exist_ok=True)
        # Starts a new file at about 1 MB and keeps one old one, so it cannot grow for ever.
        handler = RotatingFileHandler(LOG_FILE, maxBytes=1_000_000, backupCount=1, encoding="utf-8")
        handler.setFormatter(HarareTimeFormatter("%(asctime)s  %(message)s"))
    else:
        handler = logging.StreamHandler(sys.stdout)
    logger.addHandler(handler)
    return handler


def check_overdue(connection: psycopg.Connection, now: datetime, preview: bool = False) -> bool:
    """Send what is due and log what happened. Return False if anything failed."""
    alerts = find_alerts(connection, now)
    if not alerts:
        logger.info("No new alerts.")
        return True
    if preview:
        for alert in alerts:
            logger.info(f"Would send: {alert.subject}, meant for {alert.meant_for}")
        return True

    all_sent = True
    with Mailbox(load_mail_settings()) as mailbox:
        for alert in alerts:
            try:
                if send_alert(connection, alert, mailbox.send):
                    logger.info(f"Sent: {alert.subject}")
            except (smtplib.SMTPException, OSError) as error:
                all_sent = False
                logger.error(f"Not sent, will try again next time: {alert.subject} ({type(error).__name__})")
    return all_sent


def run(preview: bool) -> bool:
    """Connect and check. Every problem is logged, because nobody watches a scheduled run."""
    try:
        with connect(load_database_settings()) as connection:
            connection.autocommit = True  # so each alert is saved as soon as it is sent
            return check_overdue(connection, datetime.now(UTC), preview)
    except smtplib.SMTPAuthenticationError:
        logger.error("Gmail refused the login. Check GMAIL_ADDRESS and GMAIL_APP_PASSWORD in .env.")
    except (smtplib.SMTPException, OSError, RuntimeError, psycopg.OperationalError) as error:
        logger.error(f"The check failed: {error}")
    except Exception:
        logger.exception("The check failed in a way that was not expected.")
    return False


def main() -> None:
    handler = start_logging(to_file="--log" in sys.argv[1:])
    try:
        worked = run(preview="--preview" in sys.argv[1:])
    finally:
        logger.removeHandler(handler)
        handler.close()
    if not worked:
        sys.exit(1)  # Task Scheduler shows this as the last result


if __name__ == "__main__":
    main()
