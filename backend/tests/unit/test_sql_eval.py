"""The eval itself must be right: hand-written SQL has to agree with the pandas answers."""
import importlib.util
from pathlib import Path

import pytest

from app.utils.sql_sandbox import sql_sandbox

spec = importlib.util.spec_from_file_location("run_sql_eval", Path(__file__).parents[2] / "eval" / "run_sql_eval.py")
sql_eval = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sql_eval)

REV = '"Revenue (BDT)"'
MONTH = "strftime('%Y-%m', \"Order Date\")"
REFERENCE = [
    f"SELECT SUM({REV}) AS total FROM data",
    f'SELECT "City", SUM({REV}) AS total FROM data GROUP BY "City" ORDER BY total DESC LIMIT 1',
    f"SELECT {MONTH} AS month, SUM({REV}) AS total FROM data GROUP BY month ORDER BY month",
    'SELECT "Product", SUM("Units") AS units FROM data GROUP BY "Product" ORDER BY units DESC LIMIT 3',
    'SELECT COUNT(*) AS n FROM data WHERE "Rating" IS NULL',
    'SELECT "City", ROUND(AVG("Rating"), 2) AS rating FROM data GROUP BY "City"',
    "SELECT ROUND(100.0 * SUM(CASE WHEN \"City\" = 'Dhaka' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct FROM data",
    f"WITH s AS (SELECT {REV} AS r, ROW_NUMBER() OVER (ORDER BY {REV}) AS i, COUNT(*) OVER () AS n FROM data) "
    "SELECT AVG(r) AS median FROM s WHERE i IN ((n + 1) / 2, (n + 2) / 2)",
    f"SELECT {MONTH} AS month, COUNT(*) AS n FROM data WHERE \"City\" = 'Sylhet' GROUP BY month ORDER BY n DESC LIMIT 1",
    f'WITH t AS (SELECT "City" AS c, "Product" AS p, SUM({REV}) AS r FROM data GROUP BY 1, 2), '
    "k AS (SELECT *, RANK() OVER (PARTITION BY c ORDER BY r DESC) AS place FROM t) "
    "SELECT c, p, r FROM k WHERE place = 1",
]


@pytest.mark.parametrize("item, sql", list(zip(sql_eval.QUESTIONS, REFERENCE)), ids=range(1, 11))
def test_reference_sql_matches_pandas(item, sql):
    _, truth, ordered = item
    df = sql_eval.orders()
    with sql_sandbox(df, {"Order Date": "datetime"}) as sandbox:
        result = sandbox.run(sql)
    assert sql_eval.matches(truth(df), result, ordered)


def test_no_question_has_a_tie():
    df = sql_eval.orders()
    by_city = df.groupby("City")["Revenue (BDT)"].sum()
    by_product = df.groupby("Product")["Units"].sum()
    sylhet = df[df["City"] == "Sylhet"]["Order Date"].str[:7].value_counts()
    best = df.groupby(["City", "Product"])["Revenue (BDT)"].sum().groupby("City").nlargest(2).droplevel(0)
    assert by_city.is_unique and by_product.is_unique and (sylhet == sylhet.max()).sum() == 1
    assert best.groupby("City").nunique().eq(2).all()


def test_wrong_answers_do_not_pass():
    good = {"rows": [{"a": "x", "b": 1}, {"a": "y", "b": 2}], "truncated": False}
    assert sql_eval.matches([("x", 1), ("y", 2)], good, True)
    assert not sql_eval.matches([("y", 2), ("x", 1)], good, True)
    assert not sql_eval.matches([("x", 1)], good)
    assert not sql_eval.matches([("x", 2), ("y", 1)], good)
    assert not sql_eval.matches([("x", 1), ("y", 2)], None)
