"""The web app: creates it and defines its pages."""

from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import DatabaseSettings, load_database_settings
from app.database import is_database_available

APP_FOLDER = Path(__file__).resolve().parent

# Read once at startup, so a missing setting stops the app with a clear message.
database_settings = load_database_settings()

# FastAPI's automatic API pages are switched off: this app serves web pages.
app = FastAPI(title="Smart IT Helpdesk", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=APP_FOLDER / "static"), name="static")
templates = Jinja2Templates(directory=APP_FOLDER / "templates")


def get_database_settings() -> DatabaseSettings:
    """Pages ask for their settings here, so tests can swap in the test database."""
    return database_settings


@app.get("/", response_class=HTMLResponse)
def home(
    request: Request,
    settings: Annotated[DatabaseSettings, Depends(get_database_settings)],
):
    database_ok = is_database_available(settings)
    return templates.TemplateResponse(
        request,
        "home.html",
        {"database_ok": database_ok},
        # 200 means OK. 503 means "service unavailable".
        status_code=200 if database_ok else 503,
    )
