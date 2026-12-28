"""The web app: creates it, protects its cookies and defines the home page."""

import logging
from pathlib import Path

import psycopg
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.config import load_session_secret
from app.dependencies import Connection, CurrentStaff, FormRefused
from app.routes import accounts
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


@app.get("/")
def home(request: Request, connection: Connection, staff: CurrentStaff):
    connection.execute("SELECT 1")  # the smallest query that proves the database answers
    return render(request, "home.html", staff, database_ok=True)


@app.exception_handler(psycopg.OperationalError)
def show_database_down(request: Request, error: psycopg.OperationalError):
    # The technical reason goes to the terminal, not to the web page.
    logger.error("Database problem: %s", error)
    return render(request, "home.html", status_code=503, database_ok=False)


@app.exception_handler(FormRefused)
def show_form_refused(request: Request, error: FormRefused):
    return render(request, "form_refused.html", status_code=403)
