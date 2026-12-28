"""The home page must tell the truth about the database."""

from dataclasses import replace

from app.dependencies import database_settings, get_database_settings
from app.main import app


def test_home_page_when_database_is_connected(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "Database connected." in response.text


def test_home_page_when_database_is_down(client):
    # Nothing listens on port 1, so this imitates a stopped database.
    unreachable = replace(database_settings, host="127.0.0.1", port="1")
    app.dependency_overrides[get_database_settings] = lambda: unreachable

    response = client.get("/")

    assert response.status_code == 503
    assert "Database not connected." in response.text
    # Technical details belong in the terminal, not on the page.
    assert "127.0.0.1" not in response.text
    assert database_settings.user not in response.text
