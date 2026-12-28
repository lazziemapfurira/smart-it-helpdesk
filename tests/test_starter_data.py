"""The starter data must be complete, fictional and safe to add twice."""

from scripts.add_starter_data import NO_PASSWORD, add_starter_data


def test_starter_data_is_added_only_once(db):
    assert add_starter_data(db) == {"teams": 4, "categories": 9, "staff": 12}
    assert add_starter_data(db) == {"teams": 0, "categories": 0, "staff": 0}


def test_running_it_again_keeps_later_changes(db):
    add_starter_data(db)
    db.execute("UPDATE staff SET department = 'Marketing' WHERE email LIKE 'rudo.%'")

    add_starter_data(db)

    row = db.execute("SELECT department FROM staff WHERE email LIKE 'rudo.%'").fetchone()
    assert row[0] == "Marketing"


def test_every_team_has_a_technician(db):
    add_starter_data(db)

    empty_teams = db.execute(
        """
        SELECT teams.name
        FROM teams
        LEFT JOIN staff ON staff.team_id = teams.team_id AND staff.role = 'technician'
        WHERE staff.staff_id IS NULL
        """
    ).fetchall()

    assert empty_teams == []


def test_staff_are_fictional_and_have_no_password_yet(db):
    add_starter_data(db)

    rows = db.execute("SELECT email, password_hash FROM staff").fetchall()

    assert all(email.endswith(".example") for email, _ in rows)
    assert all(password_hash == NO_PASSWORD for _, password_hash in rows)
