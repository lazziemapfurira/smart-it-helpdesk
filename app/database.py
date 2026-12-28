"""Connects to PostgreSQL."""

import psycopg

from app.config import DatabaseSettings


def connect(settings: DatabaseSettings) -> psycopg.Connection:
    return psycopg.connect(
        host=settings.host,
        port=settings.port,
        dbname=settings.name,
        user=settings.user,
        password=settings.password,
        connect_timeout=3,  # seconds, so a page never hangs if the database is down
    )
