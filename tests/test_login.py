"""Only active staff with the right password get in, and forms are protected."""

import re

import pytest

from app.services.passwords import UNKNOWN_ACCOUNT_HASH, hash_password
from scripts.add_starter_data import add_starter_data
from scripts.set_demo_passwords import set_demo_passwords

EMAIL = "rudo.example@musasaridge.example"
PASSWORD = "correct-horse-battery"


@pytest.fixture
def staff_db(db):
    """Starter staff, with a password set for one of them."""
    add_starter_data(db)
    db.execute(
        "UPDATE staff SET password_hash = %s WHERE email = %s", (hash_password(PASSWORD), EMAIL)
    )
    return db


def read_token(page):
    return re.search(r'name="form_token" value="([^"]+)"', page.text).group(1)


def log_in(client, email=EMAIL, password=PASSWORD):
    token = read_token(client.get("/login"))
    return client.post("/login", data={"form_token": token, "email": email, "password": password})


def test_right_details_log_in(client_with_db, staff_db):
    response = log_in(client_with_db)

    assert response.status_code == 303
    assert "logged in as Rudo Example (requester)" in client_with_db.get("/").text


def test_email_ignores_capitals_and_spaces(client_with_db, staff_db):
    assert log_in(client_with_db, email=f"  {EMAIL.upper()} ").status_code == 303


@pytest.mark.parametrize(
    ("email", "password"),
    [
        (EMAIL, "wrong-password"),
        (EMAIL, ""),
        ("nobody@musasaridge.example", PASSWORD),
        ("tino.example@musasaridge.example", "!"),  # this account has no password yet
        ("' OR 1=1 --", PASSWORD),
    ],
)
def test_wrong_details_are_refused_with_one_message(client_with_db, staff_db, email, password):
    response = log_in(client_with_db, email, password)

    assert response.status_code == 401
    assert "Check your email and password" in response.text
    assert "logged in as" not in client_with_db.get("/").text


def test_disabled_account_cannot_log_in(client_with_db, staff_db):
    staff_db.execute("UPDATE staff SET is_active = false WHERE email = %s", (EMAIL,))

    assert log_in(client_with_db).status_code == 401


def test_disabling_an_account_ends_its_session(client_with_db, staff_db):
    log_in(client_with_db)
    staff_db.execute("UPDATE staff SET is_active = false WHERE email = %s", (EMAIL,))

    assert "logged in as" not in client_with_db.get("/").text


def test_logging_out_ends_the_session(client_with_db, staff_db):
    log_in(client_with_db)
    token = read_token(client_with_db.get("/"))

    response = client_with_db.post("/logout", data={"form_token": token})

    assert response.status_code == 303
    assert "logged in as" not in client_with_db.get("/").text


def test_login_cookie_has_its_protections(client_with_db, staff_db):
    cookie = log_in(client_with_db).headers["set-cookie"].lower()

    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=lax" in cookie


def test_altered_cookie_is_ignored(client_with_db, staff_db):
    log_in(client_with_db)
    cookie = client_with_db.cookies["helpdesk_session"]
    client_with_db.cookies.clear()
    client_with_db.cookies.set("helpdesk_session", "x" + cookie[1:])

    assert "logged in as" not in client_with_db.get("/").text


@pytest.mark.parametrize("token", ["", "made-up", "é"])
def test_login_form_without_our_token_is_refused(client_with_db, staff_db, token):
    client_with_db.get("/login")

    response = client_with_db.post(
        "/login", data={"form_token": token, "email": EMAIL, "password": PASSWORD}
    )

    assert response.status_code == 403
    assert "logged in as" not in client_with_db.get("/").text


def test_logout_without_our_token_is_refused(client_with_db, staff_db):
    log_in(client_with_db)

    assert client_with_db.post("/logout").status_code == 403
    assert "logged in as" in client_with_db.get("/").text


def test_typed_text_cannot_add_html_to_the_page(client_with_db, staff_db):
    response = log_in(client_with_db, email='"><script>alert(1)</script>')

    assert "<script>" not in response.text


def test_password_is_stored_only_as_an_argon2_hash(staff_db):
    stored = staff_db.execute(
        "SELECT password_hash FROM staff WHERE email = %s", (EMAIL,)
    ).fetchone()[0]

    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored
    assert stored != hash_password(PASSWORD)  # each hash gets its own random salt


def test_app_uses_strong_hash_settings():
    # This hash is made as the app starts, before tests switch to the light setting.
    assert "m=65536,t=3,p=4" in UNKNOWN_ACCOUNT_HASH


def test_demo_passwords_are_set_for_all_starter_staff(db):
    add_starter_data(db)

    assert set_demo_passwords(db, PASSWORD) == 12


@pytest.mark.parametrize("password", ["too-short", "replace-with-a-demo-password"])
def test_weak_demo_password_is_refused(db, password):
    with pytest.raises(RuntimeError, match="DEMO_PASSWORD"):
        set_demo_passwords(db, password)
