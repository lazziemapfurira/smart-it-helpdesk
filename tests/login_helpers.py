"""Logging in through the real form, shared by the page tests."""

import re

EMAIL = "rudo.example@musasaridge.example"
PASSWORD = "correct-horse-battery"


def read_token(page):
    return re.search(r'name="form_token" value="([^"]+)"', page.text).group(1)


def log_in(client, email=EMAIL, password=PASSWORD):
    token = read_token(client.get("/login"))
    return client.post("/login", data={"form_token": token, "email": email, "password": password})
