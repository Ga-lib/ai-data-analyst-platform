"""
Scores the "Ask in SQL" mode: ten plain-English questions, answers checked with pandas.

    python eval/run_sql_eval.py      # needs GROQ_API_KEY

It uses the same code path as the app, including the one retry after a failed query.
The data is made up, with a messy column name and missing values.
"""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def orders() -> pd.DataFrame:
    rng = np.random.default_rng(13)
    units = rng.integers(1, 7, 400)
    df = pd.DataFrame({
        "Order Date": pd.date_range("2026-01-01", periods=360).strftime("%Y-%m-%d")[rng.integers(0, 360, 400)],
        "City": rng.choice(["Dhaka", "Chattogram", "Sylhet", "Khulna"], 400, p=[0.4, 0.3, 0.2, 0.1]),
        "Product": rng.choice(["ring", "clip", "nails", "chain", "bangle"], 400),
        "Units": units,
        "Revenue (BDT)": units * rng.choice([80, 100, 150, 220], 400),
        "Rating": rng.integers(1, 6, 400).astype(float),
    })
    df.loc[rng.choice(400, 60, replace=False), "Rating"] = np.nan
    return df


def _pairs(series: pd.Series) -> list[tuple]:
    return list(series.items())


# question, the pandas answer as rows, whether the order of the rows matters
QUESTIONS = [
    ("What is the total revenue?", lambda d: [(d["Revenue (BDT)"].sum(),)], False),
    ("Which city has the highest total revenue?",
     lambda d: [(d.groupby("City")["Revenue (BDT)"].sum().idxmax(),)], False),
    ("Show the total revenue for each month.",
     lambda d: _pairs(d.groupby(d["Order Date"].str[:7])["Revenue (BDT)"].sum()), False),
    ("What are the top 3 products by units sold, with the units?",
     lambda d: _pairs(d.groupby("Product")["Units"].sum().nlargest(3)), True),
    ("How many orders have no rating?", lambda d: [(d["Rating"].isna().sum(),)], False),
    ("What is the average rating for each city?", lambda d: _pairs(d.groupby("City")["Rating"].mean()), False),
    ("What percentage of orders came from Dhaka?", lambda d: [((d["City"] == "Dhaka").mean() * 100,)], False),
    ("What is the median revenue per order?", lambda d: [(d["Revenue (BDT)"].median(),)], False),
    ("Which month had the most orders in Sylhet?",
     lambda d: [(d[d["City"] == "Sylhet"]["Order Date"].str[:7].value_counts().idxmax(),)], False),
    ("For each city, what is its best selling product by revenue?",
     lambda d: list(d.groupby(["City", "Product"])["Revenue (BDT)"].sum().groupby("City").idxmax()), False),
]


def same(expected, value) -> bool:
    if isinstance(expected, str):
        return str(value).strip().lower() == expected.lower()
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return abs(value - float(expected)) <= 0.011  # results are rounded to 2 places


def matches(expected: list[tuple], result: dict | None, ordered: bool = False) -> bool:
    """Same number of rows, and every expected value is in its row. Extra columns are fine."""
    if not result or result["truncated"] or len(result["rows"]) != len(expected):
        return False

    def fits(want, row):
        return all(any(same(w, value) for value in row.values()) for w in want)

    if ordered:
        return all(fits(want, row) for want, row in zip(expected, result["rows"]))
    left = list(result["rows"])
    for want in expected:
        found = next((row for row in left if fits(want, row)), None)
        if found is None:
            return False
        left.remove(found)
    return True


def main() -> None:
    from app.agents.sql_query_agent import write_and_run
    from app.core.llm import GROQ_MODEL
    from app.utils.data_profiling import profile_dataframe
    from app.utils.sql_sandbox import sql_sandbox

    df = orders()
    types = {c.name: c.detected_type for c in profile_dataframe(df)}
    report = []
    for question, truth, ordered in QUESTIONS:
        start = time.time()
        with sql_sandbox(df, types) as sandbox:
            outcome = write_and_run(question, sandbox)
        ok = matches(truth(df), outcome["result"], ordered)
        report.append({"question": question, "correct": ok, "attempts": outcome["attempts"],
                       "seconds": round(time.time() - start, 1), "sql": outcome["sql"], "error": outcome["error"]})
        print(f"{'PASS' if ok else 'FAIL'}  {question}  (attempts {outcome['attempts']})")
        if not ok:
            print(f"      expected {truth(df)}\n      got {json.dumps(outcome['result'])[:600]}\n      sql {outcome['sql']}")
        time.sleep(8)  # stay inside the free Groq rate limit

    score = sum(r["correct"] for r in report)
    print(f"\nSQL eval: {score}/{len(report)} correct with {GROQ_MODEL}, "
          f"median {np.median([r['seconds'] for r in report]):.1f}s to write and run")
    Path(ROOT / "eval" / "sql_eval_result.json").write_text(
        json.dumps({"model": GROQ_MODEL, "score": score, "total": len(report), "questions": report}, indent=2) + "\n"
    )


if __name__ == "__main__":
    for name in ("FIREBASE_PROJECT_ID", "JWT_SECRET_KEY"):
        os.environ.setdefault(name, "not-used-here")
    if not os.environ.get("GROQ_API_KEY") and not (ROOT / ".env").exists():
        sys.exit("GROQ_API_KEY is not set.")
    os.chdir(ROOT)
    main()
