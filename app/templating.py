"""Turns a template into a page. Jinja2 escapes all text it puts into the HTML."""

from datetime import UTC, datetime
from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.dependencies import form_token
from app.services.accounts import Staff
from app.services.deadlines import harare_time

templates = Jinja2Templates(directory=Path(__file__).resolve().parent / "templates")
templates.env.filters["harare_time"] = harare_time


def render(
    request: Request,
    template: str,
    staff: Staff | None = None,
    status_code: int = 200,
    **values,
) -> HTMLResponse:
    """Build a page, always passing what the shared layout in base.html needs."""
    context = {
        "staff": staff,
        "form_token": lambda: form_token(request),
        "now": datetime.now(UTC),
        **values,
    }
    return templates.TemplateResponse(request, template, context, status_code=status_code)
