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

from app.main import app  # noqa: E402


@pytest.fixture
def client():
    """A pretend browser that requests pages without starting a server."""
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
