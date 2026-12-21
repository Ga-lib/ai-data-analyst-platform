import re

import numpy as np
import pandas as pd

MIN_PERIODS = 8  # fewer time periods than this is not enough to forecast
MIN_FILLED_SHARE = 0.6  # at least this share of periods must contain data
MAX_TARGETS = 2
MAX_HISTORY_POINTS = 60
Z_95 = 1.96

# Per time step: pandas frequency, how far ahead to forecast, and the seasonal cycle length.
FREQUENCIES = {
    "day": {"freq": "D", "horizon": 14, "season": 7},
    "week": {"freq": "W-MON", "horizon": 8, "season": 0},
    "month": {"freq": "MS", "horizon": 6, "season": 12},
}
ID_LIKE = re.compile(r"(^|_)(id|index|idx|key|number|no)$|^id", re.IGNORECASE)
AVERAGE_LIKE = re.compile(r"price|rate|ratio|score|temp|age|percent|pct|avg|average|mean|rating", re.IGNORECASE)
TOTAL_LIKE = re.compile(r"revenue|sales|amount|total|units|quantity|qty|count|profit|cost|spend|volume", re.IGNORECASE)


def _not_possible(reason: str) -> dict:
    return {"possible": False, "reason": reason, "forecasts": []}


def _find_date_column(df: pd.DataFrame, columns: list[dict]) -> tuple[str, pd.Series] | None:
    for col in columns:
        name = col["name"]
        if col.get("detected_type") != "datetime" or name not in df.columns:
            continue
        parsed = pd.to_datetime(df[name], errors="coerce")
        if parsed.notna().sum() >= MIN_PERIODS:
            return name, parsed
    return None


def _target_columns(df: pd.DataFrame, columns: list[dict]) -> list[str]:
    """Numeric columns worth forecasting: skips id/index-like columns, prefers totals like sales or units."""
    candidates = []
    for col in columns:
        name = col["name"]
        if col.get("detected_type") != "numerical" or name not in df.columns:
            continue
        if ID_LIKE.search(name):
            continue
        values = pd.to_numeric(df[name], errors="coerce").dropna()
        if len(values) < MIN_PERIODS or values.nunique() < 3:
            continue
        if values.is_unique and values.is_monotonic_increasing:  # a running counter, not a measurement
            continue
        candidates.append(name)
    candidates.sort(key=lambda n: (0 if TOTAL_LIKE.search(n) else 1 if not AVERAGE_LIKE.search(n) else 2))
    return candidates[:MAX_TARGETS]


def _aggregate(dates: pd.Series, values: pd.Series, how: str, freq: str) -> tuple[pd.Series, pd.Series]:
    """Groups values into time periods. Returns the per-period value and how many rows fell in each period."""
    frame = pd.DataFrame({"v": values.values}, index=pd.DatetimeIndex(dates.values)).sort_index()
    grouped = frame["v"].resample(freq, label="left", closed="left")
    counts = grouped.count()
    series = grouped.sum() if how == "sum" else grouped.mean().where(counts > 0)
    return series, counts


def _pick_frequency(dates: pd.Series, values: pd.Series, how: str) -> tuple[str, pd.Series] | None:
    """Finest time step that has enough periods and mostly non-empty ones."""
    for key in ("day", "week", "month"):
        series, counts = _aggregate(dates, values, how, FREQUENCIES[key]["freq"])
        if len(series) < MIN_PERIODS:
            continue
        if (counts > 0).mean() >= MIN_FILLED_SHARE:
            return key, series.fillna(series.mean())
    return None


def _fit_predict(y: np.ndarray, horizon: int, season: int) -> tuple[np.ndarray, np.ndarray, str]:
    """
    Linear trend, plus an additive seasonal pattern when there are at least
    two full cycles and it clearly reduces the error. Returns the forecast,
    the 95% prediction half-width for each step, and the method name.
    """
    n = len(y)
    t = np.arange(n, dtype=float)
    slope, intercept = np.polyfit(t, y, 1)
    trend = intercept + slope * t
    residual = y - trend
    sigma_trend = float(residual.std(ddof=2)) if n > 2 else 0.0

    seasonal = np.zeros(season) if season else None
    method = "linear trend"
    if season and n >= 2 * season:
        positions = np.arange(n) % season
        pattern = np.array([residual[positions == k].mean() for k in range(season)])
        pattern -= pattern.mean()
        sigma_seasonal = float((residual - pattern[positions]).std(ddof=2 + season - 1)) if n > season + 2 else sigma_trend
        if sigma_seasonal < 0.9 * sigma_trend:
            seasonal, sigma_trend, method = pattern, sigma_seasonal, "linear trend with seasonality"

    future_t = np.arange(n, n + horizon, dtype=float)
    forecast = intercept + slope * future_t
    if seasonal is not None and method != "linear trend":
        forecast = forecast + seasonal[np.arange(n, n + horizon) % season]

    sxx = float(((t - t.mean()) ** 2).sum()) or 1.0
    widening = np.sqrt(1 + 1 / n + (future_t - t.mean()) ** 2 / sxx)
    return forecast, Z_95 * sigma_trend * widening, method


def _backtest_error(y: np.ndarray, horizon: int, season: int) -> float | None:
    """Hide the last few periods, forecast them, and report the error as a percent of the real total."""
    holdout = max(2, min(horizon, len(y) // 4))
    if len(y) - holdout < MIN_PERIODS - 2:
        return None
    predicted, _, _ = _fit_predict(y[:-holdout], holdout, season)
    actual = y[-holdout:]
    total = float(np.abs(actual).sum())
    if total == 0:
        return None
    return round(float(np.abs(actual - predicted).sum()) / total * 100, 1)


def forecast_dataset(df: pd.DataFrame, columns: list[dict]) -> dict:
    """
    Forecasts the next periods of up to two numeric columns using plain
    statistics (no AI). Needs a date column and at least 8 time periods.
    """
    found = _find_date_column(df, columns)
    if found is None:
        return _not_possible("No date column was found, so a time forecast is not possible.")
    date_name, dates = found

    targets = _target_columns(df, columns)
    if not targets:
        return _not_possible("No suitable numeric column was found to forecast.")

    forecasts = []
    frequency = None
    for name in targets:
        values = pd.to_numeric(df[name], errors="coerce")
        valid = dates.notna() & values.notna()
        if valid.sum() < MIN_PERIODS:
            continue
        how = "mean" if AVERAGE_LIKE.search(name) and not TOTAL_LIKE.search(name) else "sum"
        picked = _pick_frequency(dates[valid], values[valid], how)
        if picked is None:
            continue
        key, series = picked
        cfg = FREQUENCIES[key]
        y = series.to_numpy(dtype=float)
        horizon = min(cfg["horizon"], max(2, len(y) // 2))

        predicted, half_width, method = _fit_predict(y, horizon, cfg["season"])
        floor_at_zero = bool((y >= 0).all())
        if floor_at_zero:
            predicted = np.maximum(predicted, 0)
        lower = predicted - half_width
        upper = predicted + half_width
        if floor_at_zero:
            lower = np.maximum(lower, 0)

        future_index = pd.date_range(series.index[-1], periods=horizon + 1, freq=cfg["freq"])[1:]
        recent_avg = float(y[-horizon:].mean())
        change = (float(predicted.mean()) - recent_avg) / abs(recent_avg) * 100 if recent_avg else 0.0
        direction = "up" if change > 5 else "down" if change < -5 else "flat"
        frequency = frequency or key

        forecasts.append({
            "column": name,
            "aggregation": how,
            "frequency": key,
            "method": method,
            "history_points": int(len(y)),
            "history": [
                {"date": d.strftime("%Y-%m-%d"), "value": round(float(v), 2)}
                for d, v in list(zip(series.index, y))[-MAX_HISTORY_POINTS:]
            ],
            "forecast": [
                {"date": d.strftime("%Y-%m-%d"), "value": round(float(p), 2), "lower": round(float(lo), 2), "upper": round(float(up), 2)}
                for d, p, lo, up in zip(future_index, predicted, lower, upper)
            ],
            "change_percent": round(change, 1),
            "direction": direction,
            "backtest_error_percent": _backtest_error(y, horizon, cfg["season"]),
        })

    if not forecasts:
        return _not_possible(
            f"There is not enough dated data. Forecasting needs at least {MIN_PERIODS} time periods that mostly contain values."
        )
    return {"possible": True, "reason": None, "date_column": date_name, "frequency": frequency, "forecasts": forecasts}
