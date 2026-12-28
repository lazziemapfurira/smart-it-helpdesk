"""The form for logging a new request."""

from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from app.dependencies import Connection, LoggedInStaff, check_form_token
from app.routes.accounts import SEE_OTHER
from app.services import tickets
from app.services.tickets import NewTicket
from app.templating import render

router = APIRouter()


def show_form(request, staff, categories, ticket, problems, status_code=200):
    return render(
        request,
        "new_ticket.html",
        staff,
        status_code,
        categories=categories,
        ticket=ticket,
        problems=problems,
        # Pairs of (value sent, text shown), like the categories.
        impacts=[(name, name) for name in tickets.IMPACTS],
        urgencies=[(name, name) for name in tickets.URGENCIES],
        longest_title=tickets.LONGEST_TITLE,
        longest_description=tickets.LONGEST_DESCRIPTION,
    )


@router.get("/tickets/new")
def new_ticket(request: Request, connection: Connection, staff: LoggedInStaff):
    return show_form(request, staff, tickets.list_categories(connection), NewTicket(), {})


@router.post("/tickets/new", dependencies=[Depends(check_form_token)])
def submit_ticket(
    request: Request,
    connection: Connection,
    staff: LoggedInStaff,
    title: Annotated[str, Form()] = "",
    description: Annotated[str, Form()] = "",
    category_id: Annotated[str, Form()] = "",
    impact: Annotated[str, Form()] = "",
    urgency: Annotated[str, Form()] = "",
):
    ticket = NewTicket(
        tickets.tidy_text(title), tickets.tidy_text(description), category_id, impact, urgency
    )
    categories = tickets.list_categories(connection)
    problems = tickets.find_problems(ticket, categories)
    if problems:
        return show_form(request, staff, categories, ticket, problems, status_code=422)

    # The requester is whoever is logged in, never a value sent by the form.
    # The home page shows this reference once, then forgets it.
    request.session["new_reference"] = tickets.create_ticket(connection, staff.staff_id, ticket)
    return RedirectResponse("/", SEE_OTHER)
