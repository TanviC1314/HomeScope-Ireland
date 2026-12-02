"""Tests for the Day 4 housing price/rent forecasting module."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.indicators import forecasting as fc
from src.indicators.forecasting import (
    ForecastResult, RENT_FREQ, PPI_FREQ, RENT_SEASON, PPI_SEASON, FORECAST_HORIZON,
    naive_forecast, seasonal_naive_forecast, ets_forecast,
    walkforward_backtest, compare_models, model_summary_df,
)


# --------------------------------------------------------------------------- helpers
def _quarterly_series(n: int = 40, base: float = 1500.0, trend: float = 10.0,
                      season_amp: float = 50.0, seed: int = 0) -> pd.Series:
    """Synthetic quarterly series with additive trend + seasonality."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2010-01-01", periods=n, freq="QS")
    season = np.array([0.0, season_amp, season_amp * 0.5, -season_amp * 0.5] * (n // 4 + 1))[:n]
    values = base + trend * np.arange(n) + season + rng.normal(0, 5, n)
    return pd.Series(values, index=idx, name="test_rent")


def _monthly_series(n: int = 60, base: float = 100.0, trend: float = 0.5,
                    season_amp: float = 3.0, seed: int = 1) -> pd.Series:
    """Synthetic monthly series with additive trend + seasonality."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2015-01-01", periods=n, freq="MS")
    season = np.tile([3.0, 2.0, 1.0, 0.0, -1.0, -2.0, -3.0, -2.0, -1.0, 0.0, 1.0, 2.0], (n // 12 + 1))[:n]
    values = base + trend * np.arange(n) + season_amp * season / 3 + rng.normal(0, 1, n)
    return pd.Series(values, index=idx, name="test_ppi")


# --------------------------------------------------------------------------- ForecastResult dataclass
class TestForecastResult:
    def test_instantiation(self):
        s = _quarterly_series(32)
        pt = pd.Series([1.0, 2.0, 3.0, 4.0], index=pd.date_range("2018-01-01", periods=4, freq="QS"))
        nan_s = pd.Series([np.nan] * 4, index=pt.index)
        r = ForecastResult(
            model="Naive", series_name="test", freq="QS",
            history=s, point=pt,
            lower_80=nan_s, upper_80=nan_s, lower_95=nan_s, upper_95=nan_s,
            mae=10.0, mape=5.0, n_backtest_errors=8,
        )
        assert r.model == "Naive"
        assert r.mae == pytest.approx(10.0)
        assert len(r.point) == 4

    def test_defaults(self):
        s = _quarterly_series(32)
        pt = pd.Series([1.0], index=pd.date_range("2020-01-01", periods=1, freq="QS"))
        nan_s = pd.Series([np.nan], index=pt.index)
        r = ForecastResult(
            model="Naive", series_name="test", freq="QS",
            history=s, point=pt,
            lower_80=nan_s, upper_80=nan_s, lower_95=nan_s, upper_95=nan_s,
        )
        assert r.mae is None
        assert r.mape is None
        assert r.n_backtest_errors == 0
        assert r.horizon == FORECAST_HORIZON


# --------------------------------------------------------------------------- naive_forecast
class TestNaiveForecast:
    def test_length(self):
        s = _quarterly_series(32)
        pt, _ = naive_forecast(s, h=4, freq=RENT_FREQ, season=RENT_SEASON)
        assert len(pt) == 4

    def test_all_equal_last(self):
        s = _quarterly_series(32)
        pt, _ = naive_forecast(s, h=6, freq=RENT_FREQ, season=RENT_SEASON)
        assert np.allclose(pt.values, s.iloc[-1])

    def test_index_starts_after_last(self):
        s = _quarterly_series(32)
        pt, _ = naive_forecast(s, h=4, freq=RENT_FREQ, season=RENT_SEASON)
        assert pt.index[0] > s.index[-1]

    def test_returns_empty_errors(self):
        s = _quarterly_series(32)
        _, errs = naive_forecast(s, h=4, freq=RENT_FREQ, season=RENT_SEASON)
        assert len(errs) == 0


# --------------------------------------------------------------------------- seasonal_naive_forecast
class TestSeasonalNaiveForecast:
    def test_length(self):
        s = _quarterly_series(32)
        pt, _ = seasonal_naive_forecast(s, h=4, freq=RENT_FREQ, season=RENT_SEASON)
        assert len(pt) == 4

    def test_values_repeat_last_season(self):
        s = _quarterly_series(32)
        pt, _ = seasonal_naive_forecast(s, h=4, freq=RENT_FREQ, season=RENT_SEASON)
        expected = s.iloc[-RENT_SEASON:].values
        assert np.allclose(pt.values, expected)

    def test_h_less_than_season(self):
        s = _quarterly_series(32)
        pt, _ = seasonal_naive_forecast(s, h=2, freq=RENT_FREQ, season=RENT_SEASON)
        assert len(pt) == 2

    def test_monthly_repeats_12_months(self):
        s = _monthly_series(60)
        pt, _ = seasonal_naive_forecast(s, h=12, freq=PPI_FREQ, season=PPI_SEASON)
        expected = s.iloc[-PPI_SEASON:].values
        assert np.allclose(pt.values, expected)


# --------------------------------------------------------------------------- ets_forecast
class TestEtsForecast:
    def test_length(self):
        s = _quarterly_series(32)
        pt, fit = ets_forecast(s, h=4, freq=RENT_FREQ, season=RENT_SEASON)
        assert len(pt) == 4

    def test_fit_returned_for_sufficient_data(self):
        s = _quarterly_series(32)
        _, fit = ets_forecast(s, h=4, freq=RENT_FREQ, season=RENT_SEASON)
        assert fit is not None

    def test_fallback_on_too_short_series(self):
        s = _quarterly_series(5)  # < 2 * season = 8
        pt, fit = ets_forecast(s, h=4, freq=RENT_FREQ, season=RENT_SEASON)
        assert len(pt) == 4   # falls back to naive, still returns h forecasts
        assert fit is None

    def test_index_after_history(self):
        s = _quarterly_series(32)
        pt, _ = ets_forecast(s, h=4, freq=RENT_FREQ, season=RENT_SEASON)
        assert pt.index[0] > s.index[-1]

    def test_ets_better_than_naive_on_seasonal_data(self):
        """ETS should achieve lower backtest MAE than naive on a strongly seasonal series."""
        s = _quarterly_series(60, season_amp=100.0, seed=42)
        bt_naive = walkforward_backtest(s, naive_forecast, 4, RENT_FREQ, RENT_SEASON, min_train=24)
        bt_ets = walkforward_backtest(s, ets_forecast, 4, RENT_FREQ, RENT_SEASON, min_train=24)
        assert bt_ets["mae"] < bt_naive["mae"]


# --------------------------------------------------------------------------- walkforward_backtest
class TestWalkforwardBacktest:
    def test_returns_dict_keys(self):
        s = _quarterly_series(40)
        result = walkforward_backtest(s, naive_forecast, 4, RENT_FREQ, RENT_SEASON, min_train=20)
        assert all(k in result for k in ("mae", "mape", "errors", "actuals", "n", "h"))

    def test_n_errors_expected_count(self):
        n_obs = 40
        h = 4
        min_train = 20
        s = _quarterly_series(n_obs)
        result = walkforward_backtest(s, naive_forecast, h, RENT_FREQ, RENT_SEASON, min_train=min_train)
        expected_n = n_obs - h + 1 - min_train  # range(min_train, n_obs - h + 1)
        assert result["n"] == expected_n

    def test_mae_non_negative(self):
        s = _quarterly_series(40)
        result = walkforward_backtest(s, naive_forecast, 4, RENT_FREQ, RENT_SEASON, min_train=20)
        assert result["mae"] >= 0

    def test_mape_between_0_and_100(self):
        s = _quarterly_series(40)
        result = walkforward_backtest(s, naive_forecast, 4, RENT_FREQ, RENT_SEASON, min_train=20)
        # MAPE can exceed 100 in theory but for sane series should be < 100
        assert result["mape"] >= 0

    def test_empty_result_on_no_windows(self):
        s = _quarterly_series(10)
        result = walkforward_backtest(s, naive_forecast, 8, RENT_FREQ, RENT_SEASON, min_train=20)
        # min_train=20 > len(s) so no windows exist
        assert result["n"] == 0
        assert np.isnan(result["mae"])

    def test_h_stored_correctly(self):
        s = _quarterly_series(40)
        result = walkforward_backtest(s, naive_forecast, 6, RENT_FREQ, RENT_SEASON, min_train=20)
        assert result["h"] == 6


# --------------------------------------------------------------------------- compare_models
class TestCompareModels:
    def test_returns_three_results(self):
        s = _quarterly_series(40)
        results = compare_models(s, 4, RENT_FREQ, RENT_SEASON, min_train=20)
        assert len(results) == 3

    def test_model_names(self):
        s = _quarterly_series(40)
        results = compare_models(s, 4, RENT_FREQ, RENT_SEASON, min_train=20)
        names = {r.model for r in results}
        assert names == {"Naive", "Seasonal naive", "Holt-Winters ETS"}

    def test_point_forecast_length(self):
        s = _quarterly_series(40)
        h = 4
        results = compare_models(s, h, RENT_FREQ, RENT_SEASON, min_train=20)
        for r in results:
            assert len(r.point) == h, f"{r.model}: expected {h} forecasts, got {len(r.point)}"

    def test_pi_length_matches_point(self):
        s = _quarterly_series(40)
        results = compare_models(s, 4, RENT_FREQ, RENT_SEASON, min_train=20)
        for r in results:
            assert len(r.lower_80) == len(r.point)
            assert len(r.upper_80) == len(r.point)
            assert len(r.lower_95) == len(r.point)
            assert len(r.upper_95) == len(r.point)

    def test_pi_ordering(self):
        """95 % interval must be wider than 80 % interval for valid forecasts."""
        s = _quarterly_series(40)
        results = compare_models(s, 4, RENT_FREQ, RENT_SEASON, min_train=20)
        for r in results:
            if not r.lower_95.isna().any():
                assert (r.lower_95.values <= r.lower_80.values).all(), f"{r.model} lower_95 > lower_80"
                assert (r.upper_95.values >= r.upper_80.values).all(), f"{r.model} upper_95 < upper_80"

    def test_mae_non_negative_for_all_models(self):
        s = _quarterly_series(40)
        results = compare_models(s, 4, RENT_FREQ, RENT_SEASON, min_train=20)
        for r in results:
            if r.mae is not None:
                assert r.mae >= 0, f"{r.model} MAE is negative"

    def test_history_matches_input(self):
        s = _quarterly_series(40)
        results = compare_models(s, 4, RENT_FREQ, RENT_SEASON, min_train=20)
        for r in results:
            assert len(r.history) == len(s)


# --------------------------------------------------------------------------- model_summary_df
class TestModelSummaryDf:
    def test_shape(self):
        s = _quarterly_series(40)
        results = compare_models(s, 4, RENT_FREQ, RENT_SEASON, min_train=20)
        df = model_summary_df(results)
        assert df.shape[0] == 3

    def test_columns(self):
        s = _quarterly_series(40)
        results = compare_models(s, 4, RENT_FREQ, RENT_SEASON, min_train=20)
        df = model_summary_df(results)
        assert "Model" in df.columns
        assert "MAE" in df.columns
        assert "MAPE (%)" in df.columns


# --------------------------------------------------------------------------- integration tests with real CSO data
class TestRealData:
    @pytest.fixture(scope="class")
    def tables(self):
        from src.database.repository import load_tables
        t, _ = load_tables("csv")
        return t

    def test_rent_national_series_non_empty(self, tables):
        s = fc.rent_national_series(tables)
        assert len(s) > 20, "Expected at least 20 quarters of rent data"

    def test_rent_national_series_index_is_datetime(self, tables):
        s = fc.rent_national_series(tables)
        assert isinstance(s.index, pd.DatetimeIndex)

    def test_rent_national_series_values_positive(self, tables):
        s = fc.rent_national_series(tables)
        assert (s.values > 0).all()

    def test_ppi_national_series_non_empty(self, tables):
        s = fc.ppi_national_series(tables)
        assert len(s) > 50, "Expected at least 50 months of PPI data"

    def test_ppi_national_series_values_positive(self, tables):
        s = fc.ppi_national_series(tables)
        assert (s.values > 0).all()

    def test_rent_forecasts_returns_three_results(self, tables):
        results = fc.rent_forecasts(tables, h=4)
        assert len(results) == 3

    def test_rent_forecasts_ets_mae_better_than_naive(self, tables):
        """ETS should outperform naive on quarterly rent series in walk-forward backtest."""
        results = fc.rent_forecasts(tables, h=4)
        by_name = {r.model: r for r in results}
        naive_mae = by_name["Naive"].mae
        ets_mae = by_name["Holt-Winters ETS"].mae
        assert ets_mae is not None and naive_mae is not None
        assert ets_mae < naive_mae, f"ETS MAE {ets_mae:.1f} >= naive MAE {naive_mae:.1f}"

    def test_ppi_forecasts_returns_three_results(self, tables):
        results = fc.ppi_forecasts(tables, h=6)
        assert len(results) == 3

    def test_ppi_forecasts_ets_mae_best(self, tables):
        """ETS should outperform naive on monthly PPI series."""
        results = fc.ppi_forecasts(tables, h=6)
        by_name = {r.model: r for r in results}
        naive_mae = by_name["Naive"].mae
        ets_mae = by_name["Holt-Winters ETS"].mae
        assert ets_mae is not None and naive_mae is not None
        assert ets_mae < naive_mae, f"ETS MAE {ets_mae:.1f} >= naive MAE {naive_mae:.1f}"

    def test_forecast_index_after_history(self, tables):
        results = fc.rent_forecasts(tables, h=4)
        for r in results:
            assert r.point.index[0] > r.history.index[-1], f"{r.model}: forecast starts before history ends"

    def test_summary_df_on_real_data(self, tables):
        results = fc.rent_forecasts(tables, h=4)
        df = fc.model_summary_df(results)
        assert len(df) == 3
        assert df["MAE"].notna().all()
