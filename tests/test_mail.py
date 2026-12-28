"""Email can only ever go to one safe address. No test here sends anything."""

import pytest

from app.services import mail

SAFE = "me@mydomain.test"


@pytest.fixture
def mail_env(monkeypatch):
    monkeypatch.setenv("GMAIL_ADDRESS", "sender@mydomain.test")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "abcd efgh ijkl mnop")
    monkeypatch.setenv("EMAIL_OVERRIDE_TO", SAFE)
    return monkeypatch


class FakeServer:
    """Stands in for Gmail and remembers what it was asked to do."""

    def __init__(self, *args, **kwargs):
        self.messages = []
        self.closed = False

    def login(self, address, password):
        self.login_details = (address, password)

    def send_message(self, message):
        self.messages.append(message)

    def close(self):
        self.closed = True


@pytest.mark.parametrize(
    "address",
    [
        "",
        "   ",
        "replace-with-your-own-address",
        "me@mydomain.test, other@mydomain.test",
        "me@mydomain.test;other@mydomain.test",
        "me@mydomain.test\nBcc: other@mydomain.test",
        "tariro.sample@musasaridge.example",
    ],
)
def test_refuses_without_one_real_override_address(mail_env, address):
    mail_env.setenv("EMAIL_OVERRIDE_TO", address)

    with pytest.raises(RuntimeError, match="EMAIL_OVERRIDE_TO"):
        mail.load_mail_settings()


def test_refuses_placeholder_gmail_details(mail_env):
    mail_env.setenv("GMAIL_APP_PASSWORD", "replace-with-the-app-password")

    with pytest.raises(RuntimeError, match="GMAIL_APP_PASSWORD"):
        mail.load_mail_settings()


def test_password_is_hidden_when_settings_are_printed(mail_env):
    assert "abcd" not in repr(mail.load_mail_settings())


def test_every_email_goes_only_to_the_override_address(mail_env):
    mail_env.setattr(mail.smtplib, "SMTP_SSL", FakeServer)

    with mail.Mailbox(mail.load_mail_settings()) as mailbox:
        mailbox.send("Overdue: HD-2027-00001", "Meant for: tariro.sample@musasaridge.example")

    [message] = mailbox.server.messages
    assert message["To"] == SAFE
    assert message["Cc"] is None
    assert message["Bcc"] is None
    assert mailbox.server.login_details == ("sender@mydomain.test", "abcdefghijklmnop")
    assert mailbox.server.closed


def test_connection_is_closed_if_login_fails(mail_env):
    servers = []

    class RefusingServer(FakeServer):
        def login(self, address, password):
            servers.append(self)
            raise mail.smtplib.SMTPAuthenticationError(535, b"refused")

    mail_env.setattr(mail.smtplib, "SMTP_SSL", RefusingServer)

    with pytest.raises(mail.smtplib.SMTPAuthenticationError):
        with mail.Mailbox(mail.load_mail_settings()):
            pass
    assert servers[0].closed


def test_real_gmail_is_blocked_during_tests(mail_env):
    with pytest.raises(AssertionError, match="real email"):
        with mail.Mailbox(mail.load_mail_settings()):
            pass
