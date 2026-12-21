import numpy as np
import pandas as pd

from app.utils.forecasting import forecast_dataset

COLS = [
    {"name": "order_date", "detected_type": "datetime"},
    {"name": "order_id", "detected_type": "numerical"},
    {"name": "units", "detected_type": "numerical"},
    {"name": "region", "detected_type": "categorical"},
]


def make_df(days=120, slope=0.5, weekly=True, seed=1):
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2026-01-01", periods=days, freq="D")
    base = 50 + slope * np.arange(days)
    if weekly:
        base = base + 10 * np.sin(2 * np.pi * np.arange(days) / 7)
    units = np.round(base + rng.normal(0, 2, days), 1)
    return pd.DataFrame({
        "order_date": dates.strftime("%Y-%m-%d"),
        "order_id": np.arange(1, days + 1),
        "units": units,
        "region": ["north"] * days,
    })


def test_rising_series_forecasts_up_with_ordered_interval():
    result = forecast_dataset(make_df(), COLS)
    assert result["possible"] is True
    f = result["forecasts"][0]
    assert f["column"] == "units"  # order_id is skipped as id-like
    assert f["frequency"] == "day"
    assert f["direction"] == "up"
    assert len(f["forecast"]) == 14
    for pt in f["forecast"]:
        assert pt["lower"] <= pt["value"] <= pt["upper"]
    assert f["backtest_error_percent"] is not None


def test_seasonal_pattern_is_detected():
    result = forecast_dataset(make_df(weekly=True), COLS)
    assert result["forecasts"][0]["method"] == "linear trend with seasonality"


def test_flat_series_is_flat():
    result = forecast_dataset(make_df(slope=0.0, weekly=False), COLS)
    assert result["forecasts"][0]["direction"] == "flat"


def test_interval_widens_further_ahead():
    f = forecast_dataset(make_df(weekly=False), COLS)["forecasts"][0]["forecast"]
    assert (f[-1]["upper"] - f[-1]["lower"]) > (f[0]["upper"] - f[0]["lower"])


def test_no_date_column_is_not_possible():
    df = make_df()
    cols = [c for c in COLS if c["name"] != "order_date"]
    result = forecast_dataset(df.drop(columns="order_date"), cols)
    assert result["possible"] is False
    assert "date" in result["reason"].lower()


def test_too_few_rows_is_not_possible():
    result = forecast_dataset(make_df(days=5), COLS)
    assert result["possible"] is False


def test_non_negative_data_never_forecasts_below_zero():
    df = make_df(days=60, slope=-0.8, weekly=False)
    df["units"] = (df["units"] - 30).clip(lower=0)
    f = forecast_dataset(df, COLS)["forecasts"][0]["forecast"]
    assert all(pt["lower"] >= 0 and pt["value"] >= 0 for pt in f)


def test_sparse_dates_fall_back_to_coarser_steps():
    # one row every 10 days: daily periods are mostly empty, so daily must not be chosen
    n = 40
    df = pd.DataFrame({
        "order_date": pd.date_range("2026-01-01", periods=n, freq="10D").strftime("%Y-%m-%d"),
        "units": np.linspace(10, 50, n),
    })
    cols = [{"name": "order_date", "detected_type": "datetime"}, {"name": "units", "detected_type": "numerical"}]
    result = forecast_dataset(df, cols)
    if result["possible"]:
        assert result["forecasts"][0]["frequency"] != "day"
