"""Applies the numbered files in sql/ to the database, each one only once.

Run from the project folder:  python -m scripts.apply_sql
"""

import hashlib
from pathlib import Path

import psycopg

from app.config import PROJECT_FOLDER, load_database_settings
from app.database import connect

SQL_FOLDER = PROJECT_FOLDER / "sql"


def apply_sql_files(connection: psycopg.Connection, folder: Path = SQL_FOLDER) -> list[str]:
    """Apply new files in number order and return their names.

    The caller commits. If one file fails, none of them are kept.
    """
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS applied_sql_files (
            file_name   text PRIMARY KEY,
            checksum    text NOT NULL,
            applied_at  timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    already_applied = dict(
        connection.execute("SELECT file_name, checksum FROM applied_sql_files").fetchall()
    )

    newly_applied = []
    for path in sorted(folder.glob("[0-9][0-9][0-9]_*.sql")):
        sql = path.read_text(encoding="utf-8")
        # A checksum is a fingerprint: change one character and it is different.
        checksum = hashlib.sha256(sql.encode("utf-8")).hexdigest()

        if path.name in already_applied:
            if already_applied[path.name] != checksum:
                raise RuntimeError(
                    f"{path.name} was edited after it was applied. "
                    "Undo the edit and put the change in a new numbered file."
                )
            continue

        connection.execute(sql)
        connection.execute(
            "INSERT INTO applied_sql_files (file_name, checksum) VALUES (%s, %s)",
            (path.name, checksum),
        )
        newly_applied.append(path.name)

    return newly_applied


def main() -> None:
    settings = load_database_settings()
    # Leaving this block saves everything. An error undoes everything.
    with connect(settings) as connection:
        newly_applied = apply_sql_files(connection)

    print(f"Database: {settings.name}")
    for name in newly_applied:
        print(f"  Applied {name}")
    if not newly_applied:
        print("  Nothing new to apply.")


if __name__ == "__main__":
    main()
