"""Sends email through Gmail, always to one safe address."""

import re
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage

from app.config import read_setting

GMAIL_SERVER = "smtp.gmail.com"
GMAIL_PORT = 465  # the connection is encrypted from the start


@dataclass(frozen=True)
class MailSettings:
    gmail_address: str
    # repr=False keeps the password out of printed output and error messages.
    app_password: str = field(repr=False)
    override_to: str


def load_mail_settings() -> MailSettings:
    """Read the settings, or refuse if there is no single safe address to send to."""
    override_to = read_setting("EMAIL_OVERRIDE_TO").strip()
    # One address only: no spaces, commas or second @ sign.
    if not re.fullmatch(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+", override_to):
        raise RuntimeError("EMAIL_OVERRIDE_TO must be one email address: your own.")
    if override_to.lower().endswith(".example"):
        raise RuntimeError("EMAIL_OVERRIDE_TO must be your own address, not a fictional one.")

    gmail_address = read_setting("GMAIL_ADDRESS").strip()
    # Google shows the app password in groups, but the spaces are not part of it.
    app_password = read_setting("GMAIL_APP_PASSWORD").replace(" ", "")
    if "replace-with" in gmail_address + app_password:
        raise RuntimeError("Fill in GMAIL_ADDRESS and GMAIL_APP_PASSWORD in .env.")
    return MailSettings(gmail_address, app_password, override_to)


class Mailbox:
    """A connection to Gmail. Use it in a with block, so that it is always closed."""

    def __init__(self, settings: MailSettings):
        self.settings = settings

    def __enter__(self) -> "Mailbox":
        self.server = smtplib.SMTP_SSL(
            GMAIL_SERVER, GMAIL_PORT, timeout=20, context=ssl.create_default_context()
        )
        try:
            self.server.login(self.settings.gmail_address, self.settings.app_password)
        except BaseException:
            self.server.close()
            raise
        return self

    def __exit__(self, *error) -> None:
        self.server.close()

    def send(self, subject: str, body: str) -> None:
        """Send one email. There is no way to choose the recipient, on purpose."""
        message = EmailMessage()
        message["From"] = self.settings.gmail_address
        message["To"] = self.settings.override_to
        message["Subject"] = subject
        message.set_content(body)
        self.server.send_message(message)
