# Copied from https://github.com/Ga-lib/sql-mcp-server (src/sql_mcp_server/guard.py), where it is tested on
# SQLite and Postgres. Make changes there first, then copy the file again.
"""Checks a query before it reaches the database.

The query is parsed into a syntax tree and the tree is checked, so tricks with
comments, casing or strings do not matter. This is the first gate only: the
database connection itself is also read-only (see sql_sandbox.py).
"""

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

MAX_SQL_CHARS = 10_000

# Statements or clauses that write, lock or run commands, wherever they appear in
# the tree. Example: Postgres accepts WITH x AS (DELETE ... RETURNING *) SELECT ...
BLOCKED_NODES = (
    exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop, exp.Alter, exp.TruncateTable,
    exp.Copy, exp.Command, exp.Set, exp.Pragma, exp.Attach, exp.Detach, exp.Transaction, exp.Commit,
    exp.Rollback, exp.Into, exp.Lock,
)  # fmt: skip

# These build very large strings from tiny queries, which a row limit cannot stop.
BLOCKED_FUNCTIONS = (exp.Repeat, exp.Pad, exp.Space)

# The parser knows the standard functions (SUM, ROUND, COALESCE...). Any function it
# does not know is refused unless it is listed here. An allow-list is used because
# databases ship many functions that read files, sleep or change state.
EXTRA_FUNCTIONS = {
    # SQLite
    "julianday", "unixepoch", "printf", "typeof", "total", "likelihood", "likely", "unlikely", "now",
    # Postgres
    "age", "to_date", "to_number", "date_bin", "make_date", "make_interval", "isfinite", "justify_days",
    "width_bucket", "quote_ident", "jsonb_typeof", "json_typeof", "jsonb_array_length", "json_array_length",
    # Both
    "trunc", "mod", "log10", "log2", "percent_rank", "cume_dist", "char_length", "octet_length",
}  # fmt: skip

SYSTEM_SCHEMAS = {"pg_catalog", "information_schema", "pg_toast"}


class UnsafeQueryError(ValueError):
    """The query is not a single, plain, read-only SELECT."""


def check_query(sql: str, dialect: str) -> str:
    """Returns the query without its trailing semicolon, or raises UnsafeQueryError."""
    if not sql or not sql.strip():
        raise UnsafeQueryError("The query is empty.")
    if len(sql) > MAX_SQL_CHARS:
        raise UnsafeQueryError(f"The query is longer than {MAX_SQL_CHARS} characters.")
    if "\x00" in sql:
        raise UnsafeQueryError("The query contains a null character.")

    try:
        parsed = sqlglot.parse(sql, dialect=dialect)
    except (SqlglotError, RecursionError) as error:
        raise UnsafeQueryError(f"The query could not be parsed: {str(error)[:300]}") from None

    # A comment after the last semicolon parses as an empty Semicolon statement.
    statements = [s for s in parsed if s is not None and not isinstance(s, exp.Semicolon)]
    if len(statements) != 1:
        raise UnsafeQueryError(f"Send exactly one statement. Found {len(statements)}.")

    tree = statements[0]
    body = tree.unnest() if isinstance(tree, exp.Subquery) else tree
    if not isinstance(body, (exp.Select, exp.SetOperation)):
        raise UnsafeQueryError("Only SELECT queries are allowed.")

    for node in tree.walk():
        if isinstance(node, BLOCKED_NODES):
            found = type(node).__name__.upper()
            raise UnsafeQueryError(f"Only plain SELECT queries are allowed. Found: {found}.")
        if isinstance(node, exp.Func):
            _check_function(node)
        if isinstance(node, exp.Table):
            _check_table(node, dialect)

    return sql.strip().rstrip(";").rstrip() if sql.strip().endswith(";") else sql.strip()


def _check_function(node: exp.Func) -> None:
    if isinstance(node, BLOCKED_FUNCTIONS):
        raise UnsafeQueryError(f"Function {node.sql_name()} is not allowed.")
    # public.lower(x) can be a user's own function with any behaviour.
    if isinstance(node.parent, exp.Dot) and node.parent.expression is node:
        raise UnsafeQueryError("Functions with a schema name are not allowed.")
    if isinstance(node, (exp.Anonymous, exp.AnonymousAggFunc)) and node.name.lower() not in EXTRA_FUNCTIONS:
        raise UnsafeQueryError(f"Function {node.name} is not on the allowed list.")


def _check_table(node: exp.Table, dialect: str) -> None:
    if dialect != "postgres":
        return
    if node.db.lower() in SYSTEM_SCHEMAS or node.name.lower().startswith("pg_"):
        raise UnsafeQueryError("System tables are not allowed. Use list_tables and describe_table instead.")
