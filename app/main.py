"""The web app: creates it, protects its cookies and defines the home page."""

import logging
from pathlib import Path

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.config import load_session_secret
from app.dependencies import Connection, CurrentStaff, FormRefused, LoginRequired, NotAllowed
from app.routes import accounts, queue, tickets, working
from app.templating import render

logger = logging.getLogger("uvicorn.error")

EIGHT_HOURS = 8 * 60 * 60  # in seconds

# FastAPI's automatic API pages are switched off: this app serves web pages.
app = FastAPI(title="Smart IT Helpdesk", docs_url=None, redoc_url=None, openapi_url=None)

# Keeps who is logged in inside a signed cookie. Browsers send it only over
# HTTPS or to this computer (https_only), hide it from JavaScript, and do not
# attach it to forms sent from other websites (same_site).
app.add_middleware(
    SessionMiddleware,
    secret_key=load_session_secret(),
    session_cookie="helpdesk_session",
    max_age=EIGHT_HOURS,
    same_site="lax",
    https_only=True,
)

app.mount("/static", StaticFiles(directory=Path(__file__).resolve().parent / "static"), name="static")
app.include_router(accounts.router)
app.include_router(tickets.router)
app.include_router(queue.router)
app.include_router(working.router)


@app.get("/")
def home(request: Request, connection: Connection, staff: CurrentStaff):
    connection.execute("SELECT 1")  # the smallest query that proves the database answers
    # Set after sending a request. Taking it out means it is shown only once.
    new_reference = request.session.pop("new_reference", None)
    return render(request, "home.html", staff, database_ok=True, new_reference=new_reference)


@app.exception_handler(psycopg.OperationalError)
def show_database_down(request: Request, error: psycopg.OperationalError):
    # The technical reason goes to the terminal, not to the web page.
    logger.error("Database problem: %s", error)
    return render(request, "home.html", status_code=503, database_ok=False)


@app.exception_handler(LoginRequired)
def send_to_login(request: Request, error: LoginRequired):
    return RedirectResponse("/login", accounts.SEE_OTHER)


@app.exception_handler(NotAllowed)
def show_not_allowed(request: Request, error: NotAllowed):
    return render(request, "not_allowed.html", error.staff, status_code=403)


@app.exception_handler(FormRefused)
def show_form_refused(request: Request, error: FormRefused):
    return render(request, "form_refused.html", status_code=403)
