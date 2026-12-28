"""Logging a request, listing your own, and the page for one ticket."""

from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from app.dependencies import Connection, LoggedInStaff, check_form_token
from app.routes.accounts import SEE_OTHER
from app.services import tickets, viewing, working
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


@router.get("/tickets")
def my_requests(request: Request, connection: Connection, staff: LoggedInStaff):
    own_tickets = viewing.list_own_tickets(connection, staff)
    return render(request, "my_requests.html", staff, tickets=own_tickets)


def show_not_found(request, staff):
    # The same page whether it is missing or someone else's, so it gives nothing away.
    return render(request, "ticket_not_found.html", staff, status_code=404)


def show_ticket_page(
    request, connection, staff, ticket, status_code=200, problem="", typed_reply="", typed_note=""
):
    return render(
        request,
        "ticket.html",
        staff,
        status_code,
        ticket=ticket,
        comments=viewing.list_comments(connection, ticket, staff),
        events=viewing.list_events(connection, ticket, staff),
        people=working.list_support_people(connection) if staff.is_support else [],
        next_statuses=working.NEXT_STATUSES[ticket.status],
        longest_comment=working.LONGEST_COMMENT,
        problem=problem,
        typed_reply=typed_reply,
        typed_note=typed_note,
    )


# This stays below /tickets/new, because the first matching address wins.
@router.get("/tickets/{reference}")
def show_ticket(request: Request, connection: Connection, staff: LoggedInStaff, reference: str):
    ticket = viewing.find_ticket(connection, reference, staff)
    if ticket is None:
        return show_not_found(request, staff)
    return show_ticket_page(request, connection, staff, ticket)
