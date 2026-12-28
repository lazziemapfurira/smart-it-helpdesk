"""Settings must fail clearly, hide the password and protect the real data."""

import pytest

from app.config import DatabaseSettings, load_database_settings, load_session_secret
from app.database import connect
from app.dependencies import database_settings
from tests.safety import check_test_database


def test_missing_setting_is_named_in_the_error(monkeypatch):
    monkeypatch.setenv("DB_USER", "")

    with pytest.raises(RuntimeError, match="DB_USER is missing"):
        load_database_settings()


def test_password_is_hidden_when_settings_are_printed():
    settings = DatabaseSettings(
        host="localhost", port="5432", name="example", user="example", password="top-secret"
    )

    assert "top-secret" not in repr(settings)


def test_app_really_uses_the_test_database():
    with connect(database_settings) as connection:
        name = connection.execute("SELECT current_database()").fetchone()[0]

    assert name.endswith("_test")


@pytest.mark.parametrize(
    ("test_name", "app_name"),
    [
        ("helpdesk_dev", "helpdesk_dev"),
        ("helpdesk_live", "helpdesk_dev"),
        ("helpdesk_test", "helpdesk_test"),
    ],
)
def test_unsafe_database_names_are_refused(test_name, app_name):
    with pytest.raises(RuntimeError, match="Refusing to run"):
        check_test_database(test_name=test_name, app_name=app_name)


@pytest.mark.parametrize("secret", ["too-short", "replace-with-a-long-random-value-1234567890"])
def test_weak_session_secret_is_refused(monkeypatch, secret):
    monkeypatch.setenv("SESSION_SECRET", secret)

    with pytest.raises(RuntimeError, match="SESSION_SECRET must be"):
        load_session_secret()
