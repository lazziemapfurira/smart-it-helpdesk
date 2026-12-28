"""Finds staff accounts and decides who may log in."""

from dataclasses import dataclass

import psycopg

from app.services.passwords import UNKNOWN_ACCOUNT_HASH, password_matches


@dataclass(frozen=True)
class Staff:
    staff_id: int
    full_name: str
    role: str

    @property
    def is_support(self) -> bool:
        return self.role in ("technician", "admin")


def check_login(connection: psycopg.Connection, email: str, password: str) -> Staff | None:
    """Return the staff member if the details are right and the account is active."""
    row = connection.execute(
        """
        SELECT staff_id, full_name, role, password_hash
        FROM staff
        WHERE email = %s AND is_active
        """,
        (email.strip().lower(),),
    ).fetchone()

    if row is None:
        password_matches(UNKNOWN_ACCOUNT_HASH, password)
        return None

    staff_id, full_name, role, password_hash = row
    if not password_matches(password_hash, password):
        return None
    return Staff(staff_id, full_name, role)


def find_active_staff(connection: psycopg.Connection, staff_id: int) -> Staff | None:
    row = connection.execute(
        "SELECT staff_id, full_name, role FROM staff WHERE staff_id = %s AND is_active",
        (staff_id,),
    ).fetchone()
    return Staff(*row) if row else None
