"""Turns a template into a page. Jinja2 escapes all text it puts into the HTML."""

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.dependencies import form_token
from app.services.accounts import Staff

templates = Jinja2Templates(directory=Path(__file__).resolve().parent / "templates")

HARARE = ZoneInfo("Africa/Harare")


def harare_time(moment: datetime) -> str:
    """Times are stored in UTC and shown in Harare time, such as 2 Mar 2027, 00:31."""
    local = moment.astimezone(HARARE)
    return f"{local.day} {local:%b %Y, %H:%M}"


templates.env.filters["harare_time"] = harare_time


def render(
    request: Request,
    template: str,
    staff: Staff | None = None,
    status_code: int = 200,
    **values,
) -> HTMLResponse:
    """Build a page, always passing what the shared layout in base.html needs."""
    context = {"staff": staff, "form_token": lambda: form_token(request), **values}
    return templates.TemplateResponse(request, template, context, status_code=status_code)
