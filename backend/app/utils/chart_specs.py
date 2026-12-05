import numpy as np
import pandas as pd

MAX_SCATTER_POINTS = 200
MAX_CATEGORIES = 10
MAX_TIME_CHARTS = 2


def build_chart_specs(df: pd.DataFrame, columns_profile: list[dict], correlations: list[dict]) -> list[dict]:
    """
    Builds chart specifications (plain JSON) from the real data.
    No LLM is involved: the numbers come straight from pandas, so they
    can never be invented. The frontend draws these specs with any
    chart library (Recharts, Plotly, etc.).
    """
    numerical = [c["name"] for c in columns_profile if c["detected_type"] == "numerical"]
    categorical = [c["name"] for c in columns_profile if c["detected_type"] == "categorical"]
    datetimes = [c["name"] for c in columns_profile if c["detected_type"] == "datetime"]

    charts: list[dict] = []

    # Histogram for each numerical column
    for col in numerical:
        series = df[col].dropna()
        if len(series) < 2:
            continue
        bins = min(10, len(series))
        counts, edges = np.histogram(series, bins=bins)
        charts.append({
            "chart_type": "histogram",
            "title": f"Distribution of {col}",
            "x_label": col,
            "y_label": "Count",
            "data": [
                {"bin": f"{edges[i]:.2f} - {edges[i + 1]:.2f}", "count": int(counts[i])}
                for i in range(len(counts))
            ],
        })

    # Bar chart for each categorical column
    for col in categorical:
        top = df[col].value_counts().head(MAX_CATEGORIES)
        if len(top) == 0:
            continue
        charts.append({
            "chart_type": "bar",
            "title": f"Count by {col}",
            "x_label": col,
            "y_label": "Count",
            "data": [{"label": str(k), "count": int(v)} for k, v in top.items()],
        })

    # Scatter plot for each strongly correlated pair
    for corr in correlations:
        a, b = corr["column_a"], corr["column_b"]
        pair = df[[a, b]].dropna().head(MAX_SCATTER_POINTS)
        if len(pair) < 2:
            continue
        charts.append({
            "chart_type": "scatter",
            "title": f"{a} vs {b} (correlation {corr['correlation']})",
            "x_label": a,
            "y_label": b,
            "data": [{"x": float(x), "y": float(y)} for x, y in zip(pair[a], pair[b])],
        })

    # Line chart: daily total of each numerical column over the first date column
    if datetimes and numerical:
        dates = pd.to_datetime(df[datetimes[0]], errors="coerce").dt.date
        for col in numerical[:MAX_TIME_CHARTS]:
            frame = pd.DataFrame({"date": dates, "value": df[col]}).dropna()
            grouped = frame.groupby("date")["value"].sum().sort_index()
            if len(grouped) < 2:
                continue
            charts.append({
                "chart_type": "line",
                "title": f"{col} over time (daily total)",
                "x_label": datetimes[0],
                "y_label": col,
                "data": [{"date": str(d), "value": float(v)} for d, v in grouped.items()],
            })

    return charts
