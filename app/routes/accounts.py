"""Logging in and out."""

from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from app.dependencies import Connection, CurrentStaff, check_form_token
from app.services.accounts import check_login
from app.templating import render

router = APIRouter()

# 303 tells the browser to load the next page normally after sending a form,
# so refreshing that page does not send the form again.
SEE_OTHER = 303


@router.get("/login")
def show_login(request: Request, staff: CurrentStaff):
    if staff:
        return RedirectResponse("/", SEE_OTHER)
    return render(request, "login.html")


@router.post("/login", dependencies=[Depends(check_form_token)])
def log_in(
    request: Request,
    connection: Connection,
    email: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
):
    staff = check_login(connection, email, password)
    if staff is None:
        # The same message every time, so it does not reveal who has an account.
        return render(request, "login.html", status_code=401, email=email, failed=True)

    request.session.clear()
    request.session["staff_id"] = staff.staff_id
    return RedirectResponse("/", SEE_OTHER)


@router.post("/logout", dependencies=[Depends(check_form_token)])
def log_out(request: Request):
    request.session.clear()
    return RedirectResponse("/login", SEE_OTHER)
