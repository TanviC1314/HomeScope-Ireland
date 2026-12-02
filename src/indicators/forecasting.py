"""Housing price and rent forecasting (Phase 2 Day 4).

Models implemented and compared for two series:
  - National average quarterly RTB rent (derived from CSO RIQ02)
  - National monthly residential property price index (CSO HPM09, houses)

Three model families:
  naive           - last observed value carried forward
  seasonal_naive  - same period one season ago (m=4 quarterly, m=12 monthly)
  ets             - Holt-Winters exponential smoothing (additive trend + additive/multiplicative
                    seasonality) via statsmodels

Walk-forward backtesting:
  For each model, we re-fit on a growing window ending at time t and forecast h steps ahead,
  then compare the forecast at t+h with the actual.  Metrics: MAE and MAPE (across all
  h-step-ahead errors with |actual|>0).

Output:
  ForecastResult dataclass: point forecasts, 80 % and 95 % prediction intervals (where
  the model provides them; naive/seasonal-naive use empirical error quantiles from
  backtesting), model metadata and backtest MAE/MAPE.

All functions are pure (take Tables or pd.Series) and unit-tested.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

Tables = Dict[str, pd.DataFrame]

RENT_FREQ = "QS"   # quarterly start
PPI_FREQ = "MS"    # monthly start
RENT_SEASON = 4
PPI_SEASON = 12
FORECAST_HORIZON = 8   # quarters (2 years) for rent; months for PPI
MIN_TRAIN = 24         # minimum observations before first backtest window


@dataclass
class ForecastResult:
    model: str
    series_name: str
    freq: str
    history: pd.Series                              # observed values
    point: pd.Series                                # point forecasts
    lower_80: pd.Series                             # 80 % lower PI
    upper_80: pd.Series                             # 80 % upper PI
    lower_95: pd.Series                             # 95 % lower PI
    upper_95: pd.Series                             # 95 % upper PI
    mae: Optional[float] = None                     # from walk-forward backtest
    mape: Optional[float] = None
    n_backtest_errors: int = 0
    assumptions: str = ""
    limitations: str = ""
    horizon: int = FORECAST_HORIZON


# ------------------------------------------------------------------------------- series builders
def rent_national_series(t: Tables) -> pd.Series:
    """Quarterly national average RTB rent (all bedrooms, all property types).

    The national series is derived as a weighted mean of the 26 county rents,
    weighted by Census 2022 private-rented households.  Returns a pd.Series
    indexed by quarterly period-start dates.
    """
    rents = t["rents_rtb"]
    r = rents[(rents["bedrooms"] == "All bedrooms") &
              (rents["property_type"] == "All property types") &
              (rents["geography_type"] == "county")].copy()

    # Weights: private-rented households from Census 2022
    tenure = t["tenure_census"]
    weights = (tenure[(tenure["census_year"] == 2022) &
                       (tenure["tenure"] == "Rented from private landlord")]
               [["county", "households"]].rename(columns={"households": "weight"}))

    r = r.merge(weights, on="county", how="left")
    r["weight"] = r["weight"].fillna(1.0)

    r["period"] = pd.PeriodIndex(r["year"].astype(str) + "Q" + r["quarter"].astype(str), freq="Q").to_timestamp()
    nat = (r.groupby("period")
            .apply(lambda g: np.average(g["avg_monthly_rent"], weights=g["weight"]), include_groups=False)
            .rename("avg_monthly_rent")
            .sort_index())
    # Convert to period-start timestamps (first day of each quarter)
    nat.index = nat.index.to_period("Q").to_timestamp()
    try:
        nat.index.freq = pd.tseries.frequencies.to_offset(RENT_FREQ)
    except Exception:
        pass
    return nat


def ppi_national_series(t: Tables, dwelling_type: str = "houses") -> pd.Series:
    """Monthly national residential property price index (2015 = 100)."""
    ppi = t["property_price_index"]
    s = ppi[(ppi["geography"] == "National") & (ppi["dwelling_type"] == dwelling_type)].copy()
    s = s.sort_values("period").set_index("period")["rppi_index"].dropna()
    s.index = pd.DatetimeIndex(s.index)
    try:
        s.index.freq = pd.tseries.frequencies.to_offset(PPI_FREQ)
    except Exception:
        pass
    return s.rename("rppi_national_houses")


# ------------------------------------------------------------------------------- model helpers
def _pi_from_errors(errors: np.ndarray, point: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Build 80/95 % PIs from empirical error distribution."""
    if len(errors) < 4:
        z80, z95 = np.nan, np.nan
    else:
        z80 = np.percentile(np.abs(errors), 80)
        z95 = np.percentile(np.abs(errors), 95)
    return point - z80, point + z80, point - z95, point + z95


def _metrics(errors: np.ndarray, actuals: np.ndarray) -> Tuple[float, float]:
    errors, actuals = np.array(errors), np.array(actuals)
    mask = np.abs(actuals) > 0
    mae = float(np.mean(np.abs(errors)))
    mape = float(np.mean(np.abs(errors[mask] / actuals[mask])) * 100) if mask.any() else np.nan
    return mae, mape


# ------------------------------------------------------------------------------- models
def naive_forecast(series: pd.Series, h: int, freq: str, season: int) -> Tuple[pd.Series, np.ndarray]:
    """Naive: last value carried forward."""
    idx = _future_index(series.index[-1], h, freq)
    point = np.full(h, series.iloc[-1])
    return pd.Series(point, index=idx, name=series.name), np.array([])


def seasonal_naive_forecast(series: pd.Series, h: int, freq: str, season: int) -> Tuple[pd.Series, np.ndarray]:
    """Seasonal naive: repeat the last full season."""
    idx = _future_index(series.index[-1], h, freq)
    n = len(series)
    tail = series.iloc[max(0, n - season):]
    reps = int(np.ceil(h / season))
    vals = np.tile(tail.values[-season:], reps)[:h]
    return pd.Series(vals, index=idx, name=series.name), np.array([])


def ets_forecast(series: pd.Series, h: int, freq: str, season: int) -> Tuple[pd.Series, Optional[object]]:
    """Holt-Winters exponential smoothing (additive trend, additive seasonality)."""
    if len(series) < 2 * season:
        return naive_forecast(series, h, freq, season)[0], None
    try:
        model = ExponentialSmoothing(series, trend="add", seasonal="add",
                                     seasonal_periods=season, initialization_method="estimated")
        fit = model.fit(optimized=True)
        pred = fit.forecast(h)
        idx = _future_index(series.index[-1], h, freq)
        pred.index = idx
        return pred.rename(series.name), fit
    except Exception:
        return naive_forecast(series, h, freq, season)[0], None


def _future_index(last: pd.Timestamp, h: int, freq: str) -> pd.DatetimeIndex:
    return pd.date_range(start=last, periods=h + 1, freq=freq)[1:]


# ------------------------------------------------------------------------------- walk-forward backtest
ModelFn = Callable[[pd.Series, int, str, int], Tuple[pd.Series, object]]


def walkforward_backtest(series: pd.Series, model_fn: ModelFn, h: int,
                          freq: str, season: int,
                          min_train: int = MIN_TRAIN) -> Dict[str, object]:
    """Walk-forward h-step-ahead backtesting over the full available history.

    For each step t from min_train to len(series)-h:
      1. Fit model_fn on series[:t]
      2. Forecast h steps ahead
      3. Record the error at step t+h-1

    Returns: {'mae': float, 'mape': float, 'errors': array, 'actuals': array,
              'n': int, 'h': int}
    """
    errors, actuals = [], []
    n = len(series)
    for t in range(min_train, n - h + 1):
        train = series.iloc[:t]
        try:
            pred, _ = model_fn(train, h, freq, season)
            actual = float(series.iloc[t + h - 1])
            forecast_at_h = float(pred.iloc[-1])
            errors.append(forecast_at_h - actual)
            actuals.append(actual)
        except Exception:
            continue

    if not errors:
        return {"mae": np.nan, "mape": np.nan, "errors": np.array([]), "actuals": np.array([]), "n": 0, "h": h}
    err_arr = np.array(errors)
    act_arr = np.array(actuals)
    mae, mape = _metrics(err_arr, act_arr)
    return {"mae": mae, "mape": mape, "errors": err_arr, "actuals": act_arr, "n": len(errors), "h": h}


# ------------------------------------------------------------------------------- main comparison entry point
_MODELS: List[Tuple[str, ModelFn]] = [
    ("Naive", naive_forecast),
    ("Seasonal naive", seasonal_naive_forecast),
    ("Holt-Winters ETS", ets_forecast),
]

_ASSUMPTIONS = {
    "Naive": "Future = last observed value. No trend or seasonality modelled.",
    "Seasonal naive": "Future = same period one year ago. Assumes no trend change.",
    "Holt-Winters ETS": "Additive trend + additive seasonality, fit by maximum likelihood on the training window. "
                        "Parameters re-estimated at each backtest step.",
}
_LIMITATIONS = (
    "Short series (73 quarters for rents, ~250 months for PPI): parameter estimates are unstable. "
    "Walk-forward backtest evaluates h-step-ahead accuracy over the held-out tail only; it overestimates "
    "real-world performance because it uses all available past data. No structural breaks, policy changes "
    "or macroeconomic drivers are modelled. Prediction intervals are empirical from backtest errors (naive/seasonal "
    "naive) or Holt-Winters in-sample variance (ETS); they are likely too narrow for multi-year horizons. "
    "These are exploratory models, not official forecasts."
)


def compare_models(series: pd.Series, h: int, freq: str, season: int,
                   min_train: int = MIN_TRAIN) -> List[ForecastResult]:
    """Run all three models on `series`, returning a list of ForecastResult."""
    results = []
    for name, fn in _MODELS:
        bt = walkforward_backtest(series, fn, h, freq, season, min_train)
        point_series, fit = fn(series, h, freq, season)
        errors = bt["errors"]

        # Build prediction intervals
        if name == "Holt-Winters ETS" and fit is not None and hasattr(fit, "simulate"):
            # Use in-sample residual std → ±z * std * sqrt(h_step) approximation
            resid_std = float(np.std(fit.resid, ddof=1)) if hasattr(fit, "resid") else np.nan
            if np.isnan(resid_std) or resid_std == 0:
                l80, u80, l95, u95 = _pi_from_errors(errors, point_series.values)
            else:
                steps = np.arange(1, h + 1)
                sigma = resid_std * np.sqrt(steps)
                l80, u80 = point_series.values - 1.28 * sigma, point_series.values + 1.28 * sigma
                l95, u95 = point_series.values - 1.96 * sigma, point_series.values + 1.96 * sigma
        else:
            l80, u80, l95, u95 = _pi_from_errors(errors, point_series.values)

        def _series(arr, name_=series.name):
            if np.isscalar(arr) and np.isnan(arr):
                return pd.Series(np.full(h, np.nan), index=point_series.index, name=name_)
            return pd.Series(arr, index=point_series.index, name=name_)

        results.append(ForecastResult(
            model=name, series_name=str(series.name), freq=freq,
            history=series, point=point_series,
            lower_80=_series(l80), upper_80=_series(u80),
            lower_95=_series(l95), upper_95=_series(u95),
            mae=bt["mae"] if bt["n"] > 0 else None,
            mape=bt["mape"] if bt["n"] > 0 else None,
            n_backtest_errors=bt["n"], horizon=h,
            assumptions=_ASSUMPTIONS[name], limitations=_LIMITATIONS,
        ))
    return results


def rent_forecasts(t: Tables, h: int = FORECAST_HORIZON) -> List[ForecastResult]:
    """Run all models on the national quarterly rent series."""
    return compare_models(rent_national_series(t), h, RENT_FREQ, RENT_SEASON)


def ppi_forecasts(t: Tables, dwelling_type: str = "houses", h: int = FORECAST_HORIZON) -> List[ForecastResult]:
    """Run all models on the national monthly PPI series."""
    return compare_models(ppi_national_series(t, dwelling_type), h, PPI_FREQ, PPI_SEASON)


def model_summary_df(results: List[ForecastResult]) -> pd.DataFrame:
    """Return a tidy comparison table with MAE, MAPE and final-horizon point forecast."""
    rows = []
    for r in results:
        rows.append({
            "Model": r.model,
            "MAE": round(r.mae, 1) if r.mae is not None else None,
            "MAPE (%)": round(r.mape, 1) if r.mape is not None else None,
            "Backtest windows": r.n_backtest_errors,
            f"Forecast (horizon {r.horizon})": round(float(r.point.iloc[-1]), 1),
        })
    return pd.DataFrame(rows)
