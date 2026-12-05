import pandas as pd

MAX_FLAGGED_PER_COLUMN = 10
MIN_ROWS = 8  # below this, outlier statistics are not meaningful


def detect_anomalies(df: pd.DataFrame, columns: list[dict]) -> dict:
    """
    Finds unusual values using plain statistics (no AI).

    Numeric outliers use two checks that must BOTH agree, to avoid false alarms:
      - IQR rule: value is outside Q1 - 1.5*IQR .. Q3 + 1.5*IQR
      - z-score:  value is more than 3 standard deviations from the mean
    Also reports duplicate rows and columns with many missing values.
    """
    result = {
        "row_count": int(len(df)),
        "enough_data": len(df) >= MIN_ROWS,
        "outliers": [],
        "duplicate_rows": int(df.duplicated().sum()),
        "high_missing_columns": [],
    }

    for col in columns:
        name = col["name"]
        if name not in df.columns:
            continue

        series = df[name]
        missing_pct = round(float(series.isna().mean()) * 100, 1)
        if missing_pct >= 20:
            result["high_missing_columns"].append({"column": name, "missing_percent": missing_pct})

        if col["detected_type"] != "numerical" or not result["enough_data"]:
            continue

        values = pd.to_numeric(series, errors="coerce").dropna()
        if len(values) < MIN_ROWS or values.std() == 0:
            continue

        q1, q3 = values.quantile(0.25), values.quantile(0.75)
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        zscores = (values - values.mean()) / values.std()

        flagged = values[((values < lower) | (values > upper)) & (zscores.abs() > 3)]
        if flagged.empty:
            continue

        result["outliers"].append({
            "column": name,
            "count": int(len(flagged)),
            "normal_range": [round(float(lower), 2), round(float(upper), 2)],
            "mean": round(float(values.mean()), 2),
            "examples": [
                {"row_index": int(idx), "value": round(float(val), 2), "z_score": round(float(zscores[idx]), 2)}
                for idx, val in flagged.head(MAX_FLAGGED_PER_COLUMN).items()
            ],
        })

    result["total_flagged"] = (
        sum(o["count"] for o in result["outliers"])
        + result["duplicate_rows"]
        + len(result["high_missing_columns"])
    )
    return result
