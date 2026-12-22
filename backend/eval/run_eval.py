"""
Measures the parts of the pipeline on data where the right answer is known.

    python eval/run_eval.py          # anomaly, forecast, sandbox: no API key
    python eval/run_eval.py --llm    # also question answering: needs .env with GROQ_API_KEY

All data is synthetic, so the scores show how the code behaves, not how it
will do on every real dataset.
"""
import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.utils.anomaly_detection import detect_anomalies  # noqa: E402
from app.utils.forecasting import forecast_dataset  # noqa: E402

SEEDS = range(50)


def eval_anomalies() -> str:
    found = planted = false_alarms = 0
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        values = rng.normal(100, 10, 500)
        spots = set(rng.choice(500, 5, replace=False).tolist())
        for i in spots:
            values[i] = 100 + rng.choice([-1, 1]) * rng.uniform(60, 120)
        out = detect_anomalies(pd.DataFrame({"v": values}), [{"name": "v", "detected_type": "numerical"}])
        flagged = {e["row_index"] for o in out["outliers"] for e in o["examples"]}
        found += len(flagged & spots)
        planted += len(spots)
        false_alarms += len(flagged - spots)
    return f"Anomaly detection: found {found}/{planted} planted outliers, {false_alarms} false alarms ({len(SEEDS)} datasets)"


def eval_forecast() -> str:
    model, naive = [], []
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        t = np.arange(120)
        sales = 200 + 0.8 * t + 30 * np.sin(2 * np.pi * t / 7) + rng.normal(0, 10, 120)
        df = pd.DataFrame({"date": pd.date_range("2026-01-01", periods=120), "sales": sales})
        columns = [{"name": "date", "detected_type": "datetime"}, {"name": "sales", "detected_type": "numerical"}]
        train, test = df.iloc[:106], sales[106:]
        result = forecast_dataset(train, columns)["forecasts"][0]
        predicted = np.array([p["value"] for p in result["forecast"]])
        actual = test[: len(predicted)]
        model.append(np.abs(actual - predicted).sum() / actual.sum() * 100)
        naive.append(np.abs(actual - train["sales"].iloc[-1]).sum() / actual.sum() * 100)
    return (f"Forecast (daily, trend + weekly pattern): {np.mean(model):.1f}% error, "
            f"against {np.mean(naive):.1f}% for 'repeat the last value' ({len(SEEDS)} datasets)")


QUESTIONS = [
    ("What is the total revenue?", lambda d: d.revenue.sum()),
    ("What is the average units per order?", lambda d: d.units.mean()),
    ("Which city has the highest total revenue?", lambda d: d.groupby("city").revenue.sum().idxmax()),
    ("Which product sold the most units?", lambda d: d.groupby("product")["units"].sum().idxmax()),
    ("How many orders came from Dhaka?", lambda d: (d.city == "Dhaka").sum()),
    ("What is the largest single order revenue?", lambda d: d.revenue.max()),
    ("How many different products are there?", lambda d: d["product"].nunique()),
    ("What is the total revenue in March 2026?", lambda d: d[d.date.str.startswith("2026-03")].revenue.sum()),
    ("What is the median revenue?", lambda d: d.revenue.median()),
    ("What share of orders had more than 3 units? Give a percentage.", lambda d: (d.units > 3).mean() * 100),
]


def shop_data() -> pd.DataFrame:
    rng = np.random.default_rng(7)
    units = rng.integers(1, 7, 300)
    product = rng.choice(["ring", "clip", "nails", "chain"], 300, p=[0.2, 0.2, 0.4, 0.2])
    return pd.DataFrame({
        "date": pd.date_range("2026-01-01", periods=300, freq="D").strftime("%Y-%m-%d")[rng.permutation(300)],
        "city": rng.choice(["Dhaka", "Chattogram", "Sylhet"], 300, p=[0.5, 0.3, 0.2]),
        "product": product,
        "units": units,
        "revenue": units * rng.choice([80, 100, 150], 300),
    })


def matches(expected, result: dict) -> bool:
    values = [result.get("value")] + list(result.get("items") or [])
    for row in (result.get("rows") or [])[:1]:
        values += list(row.values())
    for value in values:
        if isinstance(expected, str):
            if str(value).lower() == expected.lower():
                return True
        elif isinstance(value, (int, float)) and abs(value - float(expected)) <= max(0.01, abs(float(expected)) * 0.001):
            return True
    return False


def eval_questions() -> str:
    from app.agents.nl_query_agent import generate_code
    from app.utils.data_profiling import profile_dataframe
    from app.utils.safe_executor import UnsafeCodeError, run_analysis_code

    df = shop_data()
    columns = [c.model_dump() for c in profile_dataframe(df)]
    correct, seconds, lines = 0, [], []
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "shop.csv")
        df.to_csv(path, index=False)
        for question, truth in QUESTIONS:
            expected, start, ok = truth(df), time.time(), False
            try:
                code = generate_code(question, columns, df.head(3).to_json(orient="records"))
                outcome = run_analysis_code(code, path, "csv")
                ok = bool(outcome.get("ok")) and matches(expected, outcome["result"])
            except UnsafeCodeError as error:
                lines.append(f"  blocked: {question} ({error})")
            seconds.append(time.time() - start)
            correct += ok
            if not ok:
                lines.append(f"  wrong: {question} (expected {expected})")
            time.sleep(10)  # stay inside the free Groq rate limit
    head = f"Ask your data: {correct}/{len(QUESTIONS)} correct on first try, median {np.median(seconds):.1f}s"
    return "\n".join([head, *lines])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--llm", action="store_true")
    args = parser.parse_args()
    os.chdir(ROOT)
    print(eval_anomalies())
    print(eval_forecast())
    if args.llm:
        print(eval_questions())
