"""Tests for the Day 11 social housing need module."""
from __future__ import annotations

import pytest
import pandas as pd

from src.indicators import social_housing_need as shn


@pytest.fixture(scope="module")
def tables():
    from src.database.repository import load_tables
    t, _ = load_tables("csv")
    return t


class TestNationalTrend:
    def test_returns_dataframe(self, tables):
        assert isinstance(shn.national_trend(tables), pd.DataFrame)

    def test_has_7_rows(self, tables):
        df = shn.national_trend(tables)
        assert len(df) == 7

    def test_has_latest_attrs(self, tables):
        df = shn.national_trend(tables)
        assert df.attrs["latest_year"] == 2024
        assert df.attrs["latest_total"] > 0

    def test_change_since_2016_negative(self, tables):
        df = shn.national_trend(tables)
        assert df.attrs["change_since_2016_pct"] < 0

    def test_all_totals_positive(self, tables):
        df = shn.national_trend(tables)
        assert (df["total_households"] > 0).all()


class TestCountyRanking:
    def test_has_26_rows(self, tables):
        df = shn.county_ranking(tables)
        assert len(df) == 26

    def test_has_expected_columns(self, tables):
        df = shn.county_ranking(tables)
        assert {"county", "households_in_need", "need_per_1000_hh", "rank"}.issubset(df.columns)

    def test_dublin_is_highest(self, tables):
        df = shn.county_ranking(tables)
        assert df.iloc[0]["county"] == "Dublin"

    def test_rate_per_1000_positive(self, tables):
        df = shn.county_ranking(tables)
        assert (df["need_per_1000_hh"] > 0).all()

    def test_year_attr(self, tables):
        df = shn.county_ranking(tables)
        assert df.attrs["year"] == 2024


class TestChangeAnalysis:
    def test_returns_26_rows(self, tables):
        df = shn.change_analysis(tables)
        assert len(df) == 26

    def test_has_expected_columns(self, tables):
        df = shn.change_analysis(tables)
        assert {"county", "need_2016", "need_peak", "peak_year", "need_latest"}.issubset(df.columns)

    def test_peak_ge_latest(self, tables):
        df = shn.change_analysis(tables)
        assert (df["need_peak"] >= df["need_latest"]).all()

    def test_change_from_peak_non_positive(self, tables):
        df = shn.change_analysis(tables)
        # All counties' latest <= peak so pct change should be <= 0
        assert (df["change_from_peak_pct"] <= 0.01).all()


class TestCountyTrend:
    def test_returns_dataframe_for_dublin(self, tables):
        df = shn.county_trend(tables, "Dublin")
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 7

    def test_has_expected_columns(self, tables):
        df = shn.county_trend(tables, "Cork")
        assert {"year", "households_in_need", "change_pct"}.issubset(df.columns)

    def test_raises_for_bad_county(self, tables):
        with pytest.raises(ValueError):
            shn.county_trend(tables, "NonExistentCounty")


class TestNationalSummary:
    def test_returns_dict(self, tables):
        assert isinstance(shn.national_summary(tables), dict)

    def test_dublin_highest(self, tables):
        s = shn.national_summary(tables)
        assert s["highest_county"] == "Dublin"

    def test_all_improved_since_2016(self, tables):
        s = shn.national_summary(tables)
        assert s["n_counties_improved_since_2016"] == 26

    def test_latest_total_positive(self, tables):
        s = shn.national_summary(tables)
        assert s["latest_national_total"] > 0
