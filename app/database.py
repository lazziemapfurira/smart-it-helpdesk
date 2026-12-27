"""Connects to PostgreSQL."""

import logging

import psycopg

from app.config import DatabaseSettings

logger = logging.getLogger("uvicorn.error")


def connect(settings: DatabaseSettings) -> psycopg.Connection:
    return psycopg.connect(
        host=settings.host,
        port=settings.port,
        dbname=settings.name,
        user=settings.user,
        password=settings.password,
        connect_timeout=3,  # seconds, so a page never hangs if the database is down
    )


def is_database_available(settings: DatabaseSettings) -> bool:
    """Run the smallest possible query to prove that the database answers."""
    try:
        with connect(settings) as connection:
            connection.execute("SELECT 1")
        return True
    except psycopg.OperationalError as error:
        # The technical reason goes to the terminal, not to the web page.
        logger.error("Database check failed: %s", error)
        return False
