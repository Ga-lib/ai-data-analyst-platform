"""Chooses a chart for a query result. Plain rules, no AI: the chart shows exactly the returned rows."""
import re

DATE_LIKE = re.compile(r"\d{4}(-\d{2}){0,2}([ T].*)?")
TIME_NAMES = re.compile(r"\b(year|month|quarter|week|day|date|hour)\b")


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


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
    if TIME_NAMES.search(re.sub(r"[_\W]+", " ", x.lower())):
        return {"type": "line", "types": ["bar", "line"], "x": x, "y": y}
    return {"type": "scatter", "types": ["scatter", "bar"], "x": x, "y": y}
