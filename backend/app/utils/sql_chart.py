"""
Chooses a chart for a query result and puts the main numbers into words.
Plain rules, no AI: both show exactly the returned rows.
"""
import re

DATE_LIKE = re.compile(r"\d{4}(-\d{2}){0,2}([ T].*)?")
TIME_NAMES = re.compile(r"\b(year|month|quarter|week|day|date|hour)\b")


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_time_name(column: str) -> bool:
    return bool(TIME_NAMES.search(re.sub(r"[_\W]+", " ", column.lower())))


def choose_chart(columns: list[str], rows: list[dict]) -> dict | None:
    """
    Returns {"type", "types", "x", "y"} or None when a chart would say nothing
    (one row, or no numbers). `types` are the kinds the user can switch between
    and `y` lists every number column they can choose.
    """
    if len(rows) < 2:
        return None

    numbers, labels = [], []
    for column in columns:
        values = [row[column] for row in rows if row[column] is not None]
        if values:
            (numbers if all(_is_number(v) for v in values) else labels).append(column)
    if not numbers:
        return None

    if labels:
        x = labels[0]
        is_time = all(DATE_LIKE.fullmatch(str(row[x])) for row in rows if row[x] is not None)
        return {"type": "line" if is_time else "bar", "types": ["bar", "line"], "x": x, "y": numbers}

    if len(numbers) < 2:
        return None
    x, y = numbers[0], numbers[1:]
    if _is_time_name(x):
        return {"type": "line", "types": ["bar", "line"], "x": x, "y": y}
    return {"type": "scatter", "types": ["scatter", "bar"], "x": x, "y": y}


def _show(value) -> str:
    if _is_number(value):
        return f"{value:,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else f"{value:,}"
    return "empty" if value is None else str(value)


def describe_result(columns: list[str], rows: list[dict], truncated: bool, chart: dict | None) -> str:
    """The key numbers as a sentence, written by code so they can never be wrong."""
    if not rows:
        return "The query ran, but no rows matched."
    if len(rows) == 1:
        # A year is not an amount: 2026, not 2,026.
        parts = [f"{c} = {rows[0][c] if _is_time_name(c) else _show(rows[0][c])}" for c in columns[:4]]
        return f"Result: {', '.join(parts)}."
    if truncated:
        return f"There are more rows than this. Only the first {len(rows)} are shown."
    if not chart or chart["type"] == "scatter":
        return f"{len(rows)} rows."

    x, y = chart["x"], chart["y"][0]
    ranked = sorted((row for row in rows if row[y] is not None), key=lambda row: row[y])
    low, high = ranked[0], ranked[-1]
    if low[y] == high[y]:
        return f"{len(rows)} rows. {y} is {_show(low[y])} in every row that has a value."

    def named(row) -> str:
        same = sum(other[y] == row[y] for other in ranked) - 1
        label = "empty" if row[x] is None else str(row[x])
        return f"{_show(row[y])} ({label}{f' and {same} more' if same else ''})"

    return f"{len(rows)} rows. Highest {y}: {named(high)}. Lowest: {named(low)}."
