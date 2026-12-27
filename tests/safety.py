"""Stops the tests from ever running against a database with real work in it."""


def check_test_database(test_name: str, app_name: str) -> None:
    if not test_name.endswith("_test"):
        raise RuntimeError(f"Refusing to run: '{test_name}' does not end in _test.")
    if test_name == app_name:
        raise RuntimeError("Refusing to run: DB_NAME and TEST_DB_NAME are the same.")
