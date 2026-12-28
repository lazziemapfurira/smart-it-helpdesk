"""Each numbered SQL file is applied once, in order, and never edited later."""

import pytest

from scripts.apply_sql import apply_sql_files


def test_files_run_in_order_and_only_once(db, tmp_path):
    (tmp_path / "902_add_row.sql").write_text("INSERT INTO example VALUES (1);")
    (tmp_path / "901_create.sql").write_text("CREATE TABLE example (id integer);")
    (tmp_path / "notes.sql").write_text("this file has no number, so it is ignored")

    assert apply_sql_files(db, tmp_path) == ["901_create.sql", "902_add_row.sql"]
    assert apply_sql_files(db, tmp_path) == []
    assert db.execute("SELECT count(*) FROM example").fetchone()[0] == 1


def test_editing_an_applied_file_is_refused(db, tmp_path):
    file = tmp_path / "901_create.sql"
    file.write_text("CREATE TABLE example (id integer);")
    apply_sql_files(db, tmp_path)

    file.write_text("CREATE TABLE example (id bigint);")

    with pytest.raises(RuntimeError, match="901_create.sql was edited"):
        apply_sql_files(db, tmp_path)
