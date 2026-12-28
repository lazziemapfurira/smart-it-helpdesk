"""The right alerts go out, to the right people, once each."""

import smtplib
import sys
from datetime import UTC, datetime, timedelta

import pytest

from app.services import working
from app.services.alerts import find_alerts, send_alert
from app.services.deadlines import harare_time
from scripts import check_overdue
from tests.test_routing import ADMIN, new_ticket
from tests.test_work_ticket import KUDZAI, TARIRO, get_staff, move_to

MINUTE = timedelta(minutes=1)
# A P2 has 2 hours to respond and 9 to resolve. This one was logged at 08:00 in
# Harare on Wednesday 3 March 2027, so it is due at 10:00 and then at 17:00.
LOGGED = datetime(2027, 3, 3, 6, tzinfo=UTC)
RESPONSE_DUE = LOGGED + timedelta(hours=2)
RESOLUTION_DUE = LOGGED + timedelta(hours=9)


@pytest.fixture
def p2(staff_db):
    ticket_id, *_ = new_ticket(staff_db, impact="One department", urgency="High")
    staff_db.execute(
        "UPDATE tickets SET created_at = %s, response_due_at = %s, resolution_due_at = %s",
        (LOGGED, RESPONSE_DUE, RESOLUTION_DUE),
    )
    return ticket_id


def kinds(db, now):
    return [(alert.deadline, alert.alert_type) for alert in find_alerts(db, now)]


class Outbox:
    """Collects emails instead of sending them."""

    def __init__(self):
        self.subjects = []

    def __enter__(self):
        return self

    def __exit__(self, *error):
        pass

    def send(self, subject, body):
        self.subjects.append(subject)


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        # Due soon starts with a quarter of the time left: 30 minutes, then 2 h 15 min.
        (RESPONSE_DUE - 31 * MINUTE, []),
        (RESPONSE_DUE - 30 * MINUTE, [("First response", "Due soon")]),
        (RESPONSE_DUE, [("First response", "Due soon")]),
        (RESPONSE_DUE + MINUTE, [("First response", "Overdue")]),
        (
            RESOLUTION_DUE - 135 * MINUTE,
            [("First response", "Overdue"), ("Resolution", "Due soon")],
        ),
        (
            RESOLUTION_DUE + MINUTE,
            [("First response", "Overdue"), ("Resolution", "Overdue")],
        ),
    ],
)
def test_which_alerts_are_due(staff_db, p2, now, expected):
    assert kinds(staff_db, now) == expected


def test_answered_ticket_has_no_response_alert(staff_db, p2):
    staff_db.execute("UPDATE tickets SET first_responded_at = %s", (LOGGED,))

    assert kinds(staff_db, RESPONSE_DUE + MINUTE) == []


@pytest.mark.parametrize("status", ["Resolved", "Closed"])
def test_finished_ticket_has_no_alerts(staff_db, p2, status):
    move_to(staff_db, p2, status)

    assert kinds(staff_db, RESOLUTION_DUE + timedelta(days=9)) == []


def test_waiting_ticket_has_no_resolution_alert(staff_db, p2):
    move_to(staff_db, p2, "Waiting on user")
    staff_db.execute("UPDATE tickets SET clock_paused_at = %s, first_responded_at = %s", (LOGGED, LOGGED))

    assert kinds(staff_db, RESOLUTION_DUE + timedelta(days=9)) == []


def test_each_alert_goes_out_once(staff_db, p2):
    outbox = Outbox()
    for now in (RESPONSE_DUE, RESPONSE_DUE, RESPONSE_DUE + MINUTE, RESPONSE_DUE + 16 * MINUTE):
        for alert in find_alerts(staff_db, now):
            assert send_alert(staff_db, alert, outbox.send)

    assert [subject.split(":")[0] for subject in outbox.subjects] == ["Due soon", "Overdue"]


def test_moved_deadline_can_alert_again(staff_db, p2):
    late = RESOLUTION_DUE + timedelta(days=1)
    staff_db.execute("UPDATE tickets SET first_responded_at = %s", (LOGGED,))
    for alert in find_alerts(staff_db, late):
        send_alert(staff_db, alert, Outbox().send)
    assert kinds(staff_db, late) == []

    staff_db.execute("UPDATE tickets SET resolution_due_at = resolution_due_at + interval '1 hour'")

    assert kinds(staff_db, late) == [("Resolution", "Overdue")]


def test_second_run_at_the_same_time_does_not_send_a_copy(staff_db, p2):
    outbox = Outbox()
    [alert] = find_alerts(staff_db, RESPONSE_DUE)  # both runs found the same alert

    assert send_alert(staff_db, alert, outbox.send) is True
    assert send_alert(staff_db, alert, outbox.send) is False
    assert len(outbox.subjects) == 1


def test_failed_email_is_not_recorded_so_it_is_tried_again(staff_db, p2):
    def fail(subject, body):
        raise smtplib.SMTPServerDisconnected

    [alert] = find_alerts(staff_db, RESPONSE_DUE)
    with pytest.raises(smtplib.SMTPServerDisconnected):
        send_alert(staff_db, alert, fail)

    assert find_alerts(staff_db, RESPONSE_DUE) == [alert]


def test_alert_is_meant_for_the_assignee(staff_db, p2):
    kudzai = get_staff(staff_db, KUDZAI)
    working.assign(staff_db, p2, kudzai, str(kudzai.staff_id))

    assert find_alerts(staff_db, RESPONSE_DUE)[0].meant_for == f"Kudzai Sample <{KUDZAI}>"


def test_unassigned_alert_is_meant_for_the_whole_team(staff_db, p2):
    meant_for = find_alerts(staff_db, RESPONSE_DUE)[0].meant_for

    assert TARIRO in meant_for
    assert "blessing.sample" in meant_for
    assert KUDZAI not in meant_for
    assert ADMIN not in meant_for


def test_disabled_assignee_is_replaced_by_the_team_then_the_admins(staff_db, p2):
    tariro = get_staff(staff_db, TARIRO)
    working.assign(staff_db, p2, tariro, str(tariro.staff_id))

    staff_db.execute("UPDATE staff SET is_active = false WHERE email = %s", (TARIRO,))
    assert "blessing.sample" in find_alerts(staff_db, RESPONSE_DUE)[0].meant_for

    staff_db.execute("UPDATE staff SET is_active = false WHERE role = 'technician'")
    assert find_alerts(staff_db, RESPONSE_DUE)[0].meant_for == f"Farai Demo <{ADMIN}>"


def test_email_says_what_is_late_in_harare_time(staff_db, p2):
    alert = find_alerts(staff_db, RESPONSE_DUE + MINUTE)[0]

    assert alert.subject == f"Overdue: {alert.reference} (P2), first response"
    assert "was due on 3 Mar 2027, 10:00" in alert.body
    assert f"/tickets/{alert.reference}" in alert.body


# The script itself


def test_script_sends_and_then_has_nothing_new(staff_db, p2, monkeypatch, caplog):
    outbox = Outbox()
    monkeypatch.setattr(check_overdue, "load_mail_settings", lambda: None)
    monkeypatch.setattr(check_overdue, "Mailbox", lambda settings: outbox)

    assert check_overdue.check_overdue(staff_db, RESPONSE_DUE)
    assert check_overdue.check_overdue(staff_db, RESPONSE_DUE)

    assert len(outbox.subjects) == 1
    assert caplog.messages[1] == "No new alerts."


def test_preview_sends_and_records_nothing(staff_db, p2, caplog):
    assert check_overdue.check_overdue(staff_db, RESPONSE_DUE, preview=True)

    assert "Would send: Due soon" in caplog.text
    assert kinds(staff_db, RESPONSE_DUE) == [("First response", "Due soon")]


def test_script_refuses_to_send_without_the_override(staff_db, p2, monkeypatch):
    monkeypatch.setenv("EMAIL_OVERRIDE_TO", "")

    with pytest.raises(RuntimeError, match="EMAIL_OVERRIDE_TO"):
        check_overdue.check_overdue(staff_db, RESPONSE_DUE)
    assert kinds(staff_db, RESPONSE_DUE) == [("First response", "Due soon")]


def test_one_failure_does_not_stop_the_other_alerts(staff_db, p2, monkeypatch, caplog):
    class HalfBroken(Outbox):
        def send(self, subject, body):
            if "first response" in subject:
                raise smtplib.SMTPDataError(451, b"try later")
            super().send(subject, body)

    monkeypatch.setattr(check_overdue, "load_mail_settings", lambda: None)
    monkeypatch.setattr(check_overdue, "Mailbox", lambda settings: HalfBroken())

    assert not check_overdue.check_overdue(staff_db, RESOLUTION_DUE + MINUTE)

    assert "Not sent, will try again next time" in caplog.text
    assert kinds(staff_db, RESOLUTION_DUE + MINUTE) == [("First response", "Overdue")]


# The log file, which is all there is to go on when a scheduled run fails


@pytest.fixture
def log_file(tmp_path, monkeypatch, fresh_tables):
    file = tmp_path / "logs" / "check_overdue.log"
    monkeypatch.setattr(check_overdue, "LOG_FILE", file)
    monkeypatch.setattr(sys, "argv", ["check_overdue", "--log"])
    return file


def test_each_run_adds_a_line_to_the_log(log_file):
    check_overdue.main()
    check_overdue.main()

    lines = log_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert all(line.endswith("  No new alerts.") for line in lines)
    assert lines[0].startswith(harare_time(datetime.now(UTC))[:6])


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (smtplib.SMTPAuthenticationError(535, b"no"), "Gmail refused the login"),
        (TimeoutError("timed out"), "The check failed: timed out"),
        (KeyError("bug"), "not expected"),
    ],
)
def test_failed_run_is_logged_and_reported_to_task_scheduler(log_file, monkeypatch, error, message):
    def fail(*args):
        raise error

    monkeypatch.setattr(check_overdue, "find_alerts", fail)

    with pytest.raises(SystemExit) as stopped:
        check_overdue.main()

    assert stopped.value.code == 1
    assert message in log_file.read_text(encoding="utf-8")
