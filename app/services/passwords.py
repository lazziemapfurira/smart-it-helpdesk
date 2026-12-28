"""Hashes and checks passwords with Argon2, so the real password is never stored."""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher()

# Checked when an email is unknown, so that takes as long as a wrong password.
# Otherwise the response time would reveal which emails have accounts.
UNKNOWN_ACCOUNT_HASH = hasher.hash("no account uses this")


def hash_password(password: str) -> str:
    """Return a one-way hash. The same password gives a different hash each time."""
    return hasher.hash(password)


def password_matches(password_hash: str, password: str) -> bool:
    try:
        return hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        # Wrong password, or an account that has no password yet.
        return False
