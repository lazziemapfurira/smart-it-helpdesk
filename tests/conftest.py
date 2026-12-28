"""Shared test setup. pytest runs this file before any test."""

import os

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient

from app.config import read_setting
from tests.safety import check_test_database

# Point the whole app at the test database. This must happen before app.main
# is imported, because app.main reads its settings as soon as it loads.
test_database = read_setting("TEST_DB_NAME")
check_test_database(test_name=test_database, app_name=read_setting("DB_NAME"))
os.environ["DB_NAME"] = test_database
os.environ["SESSION_SECRET"] = "only-for-tests-" * 4

from app.database import connect  # noqa: E402
from app.dependencies import database_settings, get_connection  # noqa: E402
from app.main import app  # noqa: E402
from app.services import passwords  # noqa: E402
from scripts.add_starter_data import add_starter_data  # noqa: E402
from scripts.apply_sql import apply_sql_files  # noqa: E402
from tests.login_helpers import EMAIL, PASSWORD  # noqa: E402

# Hashing is slow on purpose, to slow down attackers. Tests hash many throwaway
# passwords, so they use a lighter setting. The app keeps the strong one.
passwords.hasher = PasswordHasher(time_cost=1, memory_cost=1024, parallelism=1)


@pytest.fixture(autouse=True)
def no_real_email(monkeypatch):
    """Every test runs with email blocked, so a mistake cannot send one."""

    def refuse(*args, **kwargs):
        raise AssertionError("A test tried to send a real email.")

    monkeypatch.setattr("smtplib.SMTP_SSL", refuse)
    monkeypatch.setattr("smtplib.SMTP", refuse)


@pytest.fixture
def client():
    """A pretend browser that requests pages without starting a server."""
    # https, because the login cookie is refused over plain http.
    with TestClient(app, base_url="https://testserver", follow_redirects=False) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def rebuild_tables():
    """Empty the test database and rebuild it from sql/."""
    with connect(database_settings) as connection:
        # Ask the database itself for its name before deleting anything.
        name = connection.execute("SELECT current_database()").fetchone()[0]
        if not name.endswith("_test"):
            raise RuntimeError(f"Refusing to empty '{name}'.")
        connection.execute("DROP SCHEMA IF EXISTS reporting CASCADE")
        connection.execute("DROP SCHEMA public CASCADE")
        connection.execute("CREATE SCHEMA public")
        apply_sql_files(connection)


@pytest.fixture(scope="session")
def fresh_tables():
    """Start each test run with empty tables."""
    rebuild_tables()


@pytest.fixture
def committed_staff(fresh_tables):
    """Starter staff that every connection can see, for tests that really commit."""
    with connect(database_settings) as connection:
        add_starter_data(connection)
    yield
    # History rows cannot be deleted, so clearing up means rebuilding.
    rebuild_tables()


@pytest.fixture(scope="session")
def shared_connection(fresh_tables):
    """Connecting is the slowest part of a test, so do it once per test run."""
    connection = connect(database_settings)
    yield connection
    connection.close()


@pytest.fixture
def db(shared_connection):
    """A connection whose changes are undone after each test."""
    yield shared_connection
    shared_connection.rollback()


@pytest.fixture
def staff_db(db):
    """Starter staff, with a password set for one of them."""
    add_starter_data(db)
    db.execute(
        "UPDATE staff SET password_hash = %s WHERE email = %s",
        (passwords.hash_password(PASSWORD), EMAIL),
    )
    return db


@pytest.fixture
def client_with_db(client, db):
    """A pretend browser whose pages share this test's connection, so they see
    its data and everything is undone afterwards."""
    app.dependency_overrides[get_connection] = lambda: db
    return client
