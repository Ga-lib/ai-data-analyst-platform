"""The SQL mode can only read one user's file. The rules match Ga-lib/sql-mcp-server."""
import tempfile
import time
from pathlib import Path

import pandas as pd
import pytest

from app.utils.sql_guard import UnsafeQueryError
from app.utils.sql_sandbox import SqlRunError, sql_sandbox

ORDERS = pd.DataFrame({
    "Order Date": ["2026-01-05", "2026-02-10", "2026-02-11"],
    "city": ["Dhaka", "Sylhet", None],
    "City": ["a", "b", "c"],
    "revenue": [100, 250.5, None],
    "paid": [True, False, True],
})
TYPES = {"Order Date": "datetime", "city": "categorical", "City": "text", "revenue": "numerical", "paid": "boolean"}

WRITES = [
    "INSERT INTO data VALUES (1)", "UPDATE data SET city = 'x'", "DELETE FROM data", "DROP TABLE data",
    "CREATE TABLE t AS SELECT 1", "WITH x AS (DELETE FROM data RETURNING *) SELECT * FROM x",
    "PRAGMA query_only = OFF", "ATTACH DATABASE '/tmp/other.db' AS other", "VACUUM INTO '/tmp/copy.db'",
]
MULTIPLE = ["SELECT 1; SELECT 2", "SELECT 1; DROP TABLE data"]
SLOW = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT count(*) FROM n"


@pytest.fixture
def box():
    with sql_sandbox(ORDERS, TYPES) as sandbox:
        yield sandbox


@pytest.mark.parametrize("sql", WRITES + MULTIPLE + ["SELECT load_extension('x')", "EXPLAIN SELECT 1", ""])
def test_unsafe_sql_is_refused(box, sql):
    with pytest.raises(UnsafeQueryError):
        box.run(sql)


@pytest.mark.parametrize("sql", WRITES + MULTIPLE)
def test_connection_blocks_unsafe_sql_without_the_check(box, sql):
    before = box.path.read_bytes()
    with pytest.raises(SqlRunError):
        box.run_unchecked(sql)
    assert box.path.read_bytes() == before


def test_slow_query_is_stopped(box):
    start = time.monotonic()
    with pytest.raises(SqlRunError, match="stopped after 0.5 seconds"):
        box.run(SLOW, timeout=0.5)
    assert time.monotonic() - start < 3


def test_huge_result_is_cut():
    with sql_sandbox(pd.DataFrame({"n": range(300)})) as sandbox:
        result = sandbox.run("SELECT a.n FROM data a, data b, data c")
    assert len(result["rows"]) == 100 and result["truncated"]


def test_only_this_file_is_in_the_database_and_it_is_deleted():
    with sql_sandbox(ORDERS, TYPES) as first, sql_sandbox(pd.DataFrame({"secret": [1]})) as second:
        assert first.path != second.path
        assert first.run("SELECT name FROM sqlite_master")["rows"] == [{"name": "data"}]
        with pytest.raises(SqlRunError):
            first.run('SELECT "secret" FROM data')
        folders = [first.path.parent, second.path.parent]
    assert not any(folder.exists() for folder in folders)
    assert not list(Path(tempfile.gettempdir()).glob("ask_sql_*"))


def test_file_is_deleted_after_an_error():
    with pytest.raises(RuntimeError):
        with sql_sandbox(ORDERS, TYPES) as sandbox:
            raise RuntimeError
    assert not sandbox.path.exists()


def test_columns_and_values(box):
    assert [name for name, _ in box.schema] == ["Order Date", "city", "City_2", "revenue", "paid"]
    row = box.run("SELECT * FROM data LIMIT 1")["rows"][0]
    assert row == {"Order Date": "2026-01-05", "city": "Dhaka", "City_2": "a", "revenue": 100, "paid": 1}
    assert box.run('SELECT count(*) AS n FROM data WHERE "city" IS NULL AND "revenue" IS NULL')["rows"] == [{"n": 1}]


def test_other_date_formats_become_iso():
    df = pd.DataFrame({"when": ["01/31/2026", "02/01/2026"], "at": ["2026-01-01 10:30", "2026-01-02 11:00"]})
    with sql_sandbox(df, {"when": "datetime", "at": "datetime"}) as sandbox:
        rows = sandbox.run("SELECT * FROM data")["rows"]
    assert rows[0] == {"when": "2026-01-31", "at": "2026-01-01 10:30:00"}


def test_mixed_and_numeric_column_names():
    with sql_sandbox(pd.DataFrame({2024: [1, "x"], "na\"me": [1, 2]})) as sandbox:
        assert sandbox.run('SELECT "2024", "na""me" FROM data')["rows"][1] == {"2024": "x", 'na"me': 2}


def test_wrong_column_is_an_error_not_text(box):
    with pytest.raises(SqlRunError):
        box.run('SELECT "no such column" FROM data')
