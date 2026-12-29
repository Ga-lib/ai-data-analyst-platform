"""
Runs AI-written SQL against one uploaded file.

Each request gets its own temporary SQLite file that holds a single table,
"data", made from that user's file. It is deleted when the request ends, so no
query can ever reach another user's data or the app's own database.

The safety rules come from https://github.com/Ga-lib/sql-mcp-server:
1. sql_guard.check_query() accepts one plain SELECT statement and nothing else.
2. The database file is reopened read-only, with an authorizer that only allows
   reading, a time limit, a row limit and a limit on the size of one value.
"""
import math
import os
import sqlite3
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from app.utils.sql_guard import check_query

TABLE = "data"
MAX_ROWS = 100
MAX_CELL_CHARS = 500
MAX_RESULT_CHARS = 100_000
TIMEOUT_SECONDS = 5.0
ALLOWED_ACTIONS = {
    sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE,
}


class SqlRunError(RuntimeError):
    """The query failed or was stopped. The message is safe to show."""


def _unique_names(columns) -> list[str]:
    """SQLite ignores case in column names, so "City" and "city" cannot both exist."""
    names, seen = [], set()
    for column in columns:
        base = str(column).replace("\x00", "").strip() or "column"
        name, n = base, 2
        while name.lower() in seen:
            name, n = f"{base}_{n}", n + 1
        seen.add(name.lower())
        names.append(name)
    return names


def _iso_dates(series: pd.Series) -> pd.Series:
    """Dates become 2026-03-01 text, the form SQLite's date functions understand."""
    try:
        dates = pd.to_datetime(series, errors="coerce")
        if dates.notna().sum() != series.notna().sum():
            return series
        only_days = (dates.dropna() == dates.dropna().dt.normalize()).all()
        text = dates.dt.strftime("%Y-%m-%d" if only_days else "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError, AttributeError):  # for example, mixed time zones
        return series
    return text.where(dates.notna(), None)


def prepare_frame(df: pd.DataFrame, detected_types: dict[str, str]) -> pd.DataFrame:
    """A copy that SQLite can store. detected_types comes from the saved column profile."""
    columns = {}
    for position, name in enumerate(_unique_names(df.columns)):
        series = df.iloc[:, position]
        kind = detected_types.get(str(df.columns[position]))
        if pd.api.types.is_bool_dtype(series):
            series = series.astype("Int64")
        elif kind == "datetime" or pd.api.types.is_datetime64_any_dtype(series):
            series = _iso_dates(series)
        if not pd.api.types.is_numeric_dtype(series):
            series = series.map(lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v),
                                na_action="ignore")
        columns[name] = series.reset_index(drop=True)
    return pd.DataFrame(columns)


def _clean(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, bytes):
        return f"<{len(value)} bytes>"
    if isinstance(value, str) and len(value) > MAX_CELL_CHARS:
        return value[:MAX_CELL_CHARS] + "..."
    return value


class SqlSandbox:
    def __init__(self, path: Path, schema: list[tuple[str, str]]):
        self.path = path
        self.schema = schema  # (column name, SQLite type)

    def run(self, sql: str, max_rows: int = MAX_ROWS, timeout: float = TIMEOUT_SECONDS) -> dict:
        """Checks the query, then runs it. Raises UnsafeQueryError or SqlRunError."""
        return self.run_unchecked(check_query(sql, "sqlite"), max_rows, timeout)

    def run_unchecked(self, sql: str, max_rows: int = MAX_ROWS, timeout: float = TIMEOUT_SECONDS) -> dict:
        """The locked-down connection alone. Separate so tests can prove it holds without the check."""
        connection = sqlite3.connect(f"{self.path.as_uri()}?mode=ro", uri=True)
        try:
            connection.execute("PRAGMA query_only = ON")
            connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
            connection.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
            # Without this, SQLite reads an unknown "column" as text and returns a wrong answer.
            connection.setconfig(sqlite3.SQLITE_DBCONFIG_DQS_DML, False)
            connection.set_authorizer(
                lambda action, *_: sqlite3.SQLITE_OK if action in ALLOWED_ACTIONS else sqlite3.SQLITE_DENY
            )
            deadline = time.monotonic() + timeout
            connection.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
            cursor = connection.execute(sql)
            fetched = cursor.fetchmany(max_rows + 1)
            names = _unique_names(c[0] for c in cursor.description or [])
        except sqlite3.Error as error:
            if "interrupted" in str(error):
                raise SqlRunError(f"The query was stopped after {timeout:g} seconds.") from None
            raise SqlRunError(f"SQL error: {error}") from None
        finally:
            connection.close()

        truncated = len(fetched) > max_rows
        rows, used = [], 0
        for record in fetched[:max_rows]:
            row = dict(zip(names, map(_clean, record)))
            used += sum(len(str(v)) for v in row.values())
            if used > MAX_RESULT_CHARS:
                truncated = True
                break
            rows.append(row)
        return {"columns": names, "rows": rows, "truncated": truncated}


@contextmanager
def sql_sandbox(df: pd.DataFrame, detected_types: dict[str, str] | None = None):
    """One temporary database, for one file and one request."""
    with tempfile.TemporaryDirectory(prefix="ask_sql_") as folder:
        path = Path(os.path.realpath(folder)) / "request.db"
        connection = sqlite3.connect(path)
        try:
            prepare_frame(df, detected_types or {}).to_sql(TABLE, connection, index=False, chunksize=5000)
            connection.commit()
            schema = [(r[1], r[2]) for r in connection.execute(f"PRAGMA table_info({TABLE})")]
        except sqlite3.Error as error:
            raise SqlRunError(f"This file could not be loaded into SQL: {error}") from None
        finally:
            connection.close()
        yield SqlSandbox(path, schema)
