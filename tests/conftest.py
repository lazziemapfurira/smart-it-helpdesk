"""Shared test setup. pytest runs this file before any test."""

import os

import pytest
from fastapi.testclient import TestClient

from app.config import read_setting
from tests.safety import check_test_database

# Point the whole app at the test database. This must happen before app.main
# is imported, because app.main reads its settings as soon as it loads.
test_database = read_setting("TEST_DB_NAME")
check_test_database(test_name=test_database, app_name=read_setting("DB_NAME"))
os.environ["DB_NAME"] = test_database

from app.database import connect  # noqa: E402
from app.main import app, database_settings  # noqa: E402
from scripts.apply_sql import apply_sql_files  # noqa: E402


@pytest.fixture
def client():
    """A pretend browser that requests pages without starting a server."""
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def fresh_tables():
    """Once per test run, empty the test database and rebuild it from sql/."""
    with connect(database_settings) as connection:
        # Ask the database itself for its name before deleting anything.
        name = connection.execute("SELECT current_database()").fetchone()[0]
        if not name.endswith("_test"):
            raise RuntimeError(f"Refusing to empty '{name}'.")
        connection.execute("DROP SCHEMA public CASCADE")
        connection.execute("CREATE SCHEMA public")
        apply_sql_files(connection)


@pytest.fixture
def db(fresh_tables):
    """A connection whose changes are undone after each test."""
    connection = connect(database_settings)
    yield connection
    connection.rollback()
    connection.close()
