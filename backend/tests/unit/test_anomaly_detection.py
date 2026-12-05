import pandas as pd

from app.utils.anomaly_detection import detect_anomalies

COLS = [
    {"name": "price", "detected_type": "numerical"},
    {"name": "category", "detected_type": "categorical"},
]


def make_df(prices):
    return pd.DataFrame({"price": prices, "category": ["a"] * len(prices)})


def test_flags_obvious_outlier():
    prices = [10, 11, 12, 10, 11, 12, 10, 11, 12, 10, 11, 12, 10, 11, 9999]
    result = detect_anomalies(make_df(prices), COLS)
    assert len(result["outliers"]) == 1
    out = result["outliers"][0]
    assert out["column"] == "price"
    assert out["examples"][0]["value"] == 9999.0
    assert out["examples"][0]["row_index"] == 14


def test_no_outlier_in_normal_data():
    result = detect_anomalies(make_df([10, 11, 12, 13, 14, 15, 16, 17, 18, 19]), COLS)
    assert result["outliers"] == []
    assert result["total_flagged"] == 0


def test_too_few_rows_skips_outliers():
    result = detect_anomalies(make_df([1, 2, 3, 1000]), COLS)
    assert result["enough_data"] is False
    assert result["outliers"] == []


def test_duplicates_and_missing_reported():
    df = pd.DataFrame({"price": [1.0, 1.0, None, None, 5.0], "category": list("aabbc")})
    result = detect_anomalies(df, COLS)
    assert result["duplicate_rows"] == 2  # two pairs of identical rows
    assert result["high_missing_columns"][0]["column"] == "price"


def test_constant_column_is_safe():
    result = detect_anomalies(make_df([5] * 12), COLS)
    assert result["outliers"] == []
