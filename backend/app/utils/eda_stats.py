import pandas as pd


def compute_eda_stats(df: pd.DataFrame, columns_profile: list[dict]) -> dict:
    numerical_cols = [c["name"] for c in columns_profile if c["detected_type"] == "numerical"]
    categorical_cols = [c["name"] for c in columns_profile if c["detected_type"] == "categorical"]

    stats = {
        "numerical_summary": {},
        "categorical_summary": {},
        "correlations": [],
    }

    for col in numerical_cols:
        series = df[col].dropna()
        if len(series) == 0:
            continue
        stats["numerical_summary"][col] = {
            "mean": round(float(series.mean()), 2),
            "median": round(float(series.median()), 2),
            "std": round(float(series.std()), 2) if len(series) > 1 else 0,
            "min": round(float(series.min()), 2),
            "max": round(float(series.max()), 2),
        }

    for col in categorical_cols:
        top_values = df[col].value_counts().head(5)
        stats["categorical_summary"][col] = {
            str(k): int(v) for k, v in top_values.items()
        }

    if len(numerical_cols) >= 2:
        corr_matrix = df[numerical_cols].corr(numeric_only=True)
        seen = set()
        for col_a in numerical_cols:
            for col_b in numerical_cols:
                if col_a == col_b or (col_b, col_a) in seen:
                    continue
                seen.add((col_a, col_b))
                corr_value = corr_matrix.loc[col_a, col_b]
                if pd.notna(corr_value) and abs(corr_value) > 0.3:
                    stats["correlations"].append({
                        "column_a": col_a,
                        "column_b": col_b,
                        "correlation": round(float(corr_value), 2),
                    })

    return stats