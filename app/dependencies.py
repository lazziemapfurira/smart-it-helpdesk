"""Things pages ask for: a database connection, who is logged in, a safe form."""

import secrets
from collections.abc import Iterator
from typing import Annotated

import psycopg
from fastapi import Depends, Form, Request

from app.config import DatabaseSettings, load_database_settings
from app.database import connect
from app.services.accounts import Staff, find_active_staff

# Read once at startup, so a missing setting stops the app with a clear message.
database_settings = load_database_settings()


def get_database_settings() -> DatabaseSettings:
    """Pages get their settings here, so tests can swap in different ones."""
    return database_settings


def get_connection(
    settings: Annotated[DatabaseSettings, Depends(get_database_settings)],
) -> Iterator[psycopg.Connection]:
    """Open a connection for one request. Save if it works, undo if it fails."""
    with connect(settings) as connection:
        yield connection


# "function" means changes are saved before the page is sent to the browser.
Connection = Annotated[psycopg.Connection, Depends(get_connection, scope="function")]


def get_current_staff(request: Request, connection: Connection) -> Staff | None:
    """Look the person up every time, so a disabled account stops working at once."""
    staff_id = request.session.get("staff_id")
    return find_active_staff(connection, staff_id) if staff_id else None


CurrentStaff = Annotated[Staff | None, Depends(get_current_staff)]


class LoginRequired(Exception):
    """Someone who is not logged in asked for a page that needs it."""


def require_staff(staff: CurrentStaff) -> Staff:
    if staff is None:
        raise LoginRequired
    return staff


# Pages that use this never run for a visitor who is not logged in.
LoggedInStaff = Annotated[Staff, Depends(require_staff)]


class NotAllowed(Exception):
    """Someone logged in asked for a page that their role may not see."""

    def __init__(self, staff: Staff):
        self.staff = staff


def require_support(staff: LoggedInStaff) -> Staff:
    if not staff.is_support:
        raise NotAllowed(staff)
    return staff


# For pages that only technicians and admins may use.
SupportStaff = Annotated[Staff, Depends(require_support)]


class FormRefused(Exception):
    """A form arrived without the secret value that our own pages include."""


def form_token(request: Request) -> str:
    """Return this browser session's secret form value, creating it if needed."""
    if "form_token" not in request.session:
        request.session["form_token"] = secrets.token_urlsafe(32)
    return request.session["form_token"]


def check_form_token(request: Request, form_token: Annotated[str, Form()] = "") -> None:
    """CSRF protection: refuse forms that did not come from one of our pages."""
    expected = request.session.get("form_token", "")
    if not expected or not secrets.compare_digest(expected.encode(), form_token.encode()):
        raise FormRefused
