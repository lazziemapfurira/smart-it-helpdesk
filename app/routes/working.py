"""The forms on the ticket page: assign, change status, reply and add a note."""

from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from app.dependencies import Connection, LoggedInStaff, SupportStaff, check_form_token
from app.routes.accounts import SEE_OTHER
from app.routes.tickets import show_not_found, show_ticket_page
from app.services import viewing, working
from app.services.tickets import tidy_text

# Every form here needs our token.
router = APIRouter(prefix="/tickets/{reference}", dependencies=[Depends(check_form_token)])


def make_change(request, connection, staff, reference, change, **typed):
    """Make one change if this person may see the ticket, then show the ticket again."""
    ticket = viewing.find_ticket(connection, reference, staff)
    if ticket is None:
        return show_not_found(request, staff)
    try:
        change(ticket.ticket_id)
    except working.ChangeRefused as refusal:
        # Read it again, because a colleague may have changed it meanwhile.
        ticket = viewing.find_ticket(connection, reference, staff)
        return show_ticket_page(
            request, connection, staff, ticket, status_code=422, problem=str(refusal), **typed
        )
    return RedirectResponse(f"/tickets/{ticket.reference}", SEE_OTHER)


@router.post("/assign")
def assign(
    request: Request, connection: Connection, staff: SupportStaff, reference: str,
    assignee_id: Annotated[str, Form()] = "",
):
    return make_change(
        request, connection, staff, reference,
        lambda ticket_id: working.assign(connection, ticket_id, staff, assignee_id),
    )


@router.post("/status")
def change_status(
    request: Request, connection: Connection, staff: SupportStaff, reference: str,
    status: Annotated[str, Form()] = "",
):
    return make_change(
        request, connection, staff, reference,
        lambda ticket_id: working.change_status(connection, ticket_id, staff, status),
    )


@router.post("/reply")
def reply(
    request: Request, connection: Connection, staff: LoggedInStaff, reference: str,
    body: Annotated[str, Form()] = "",
):
    body = tidy_text(body)
    return make_change(
        request, connection, staff, reference,
        lambda ticket_id: working.add_comment(connection, ticket_id, staff, body, is_internal=False),
        typed_reply=body,
    )


@router.post("/note")
def add_note(
    request: Request, connection: Connection, staff: SupportStaff, reference: str,
    body: Annotated[str, Form()] = "",
):
    body = tidy_text(body)
    return make_change(
        request, connection, staff, reference,
        lambda ticket_id: working.add_comment(connection, ticket_id, staff, body, is_internal=True),
        typed_note=body,
    )
