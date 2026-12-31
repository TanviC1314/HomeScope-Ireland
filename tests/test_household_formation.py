"""Tests for the Day 19 household formation module."""
from __future__ import annotations

import pytest
import pandas as pd

from src.indicators import household_formation as hf


@pytest.fixture(scope="module")
def tables():
    from src.database.repository import load_tables
    t, _ = load_tables("csv")
    return t


class TestNationalHhTrend:
    def test_returns_dataframe(self, tables):
        assert isinstance(hf.national_hh_trend(tables), pd.DataFrame)

    def test_has_8_rows(self, tables):
        df = hf.national_hh_trend(tables)
        assert len(df) == 8  # 1971, 1981, 1991, 2002, 2006, 2011, 2016, 2022

    def test_avg_size_declined(self, tables):
        df = hf.national_hh_trend(tables)
        assert df.iloc[-1]["avg_household_size"] < df.iloc[0]["avg_household_size"]

    def test_latest_avg_size_attr(self, tables):
        df = hf.national_hh_trend(tables)
        assert 2.0 < df.attrs["latest_avg_size"] < 4.0

    def test_latest_households_positive(self, tables):
        df = hf.national_hh_trend(tables)
        assert df.attrs["latest_households"] > 1_000_000


class TestCountyHhSize:
    def test_has_26_counties(self, tables):
        df = hf.county_hh_size(tables)
        assert df["county"].nunique() == 26

    def test_all_sizes_positive(self, tables):
        df = hf.county_hh_size(tables)
        assert (df["avg_household_size"] > 0).all()


class TestSizeDeclineRate:
    def test_has_26_rows(self, tables):
        df = hf.size_decline_rate(tables)
        assert len(df) == 26

    def test_all_declined(self, tables):
        df = hf.size_decline_rate(tables)
        assert (df["decline_abs"] > 0).all()

    def test_has_fastest_decline_bool(self, tables):
        df = hf.size_decline_rate(tables)
        assert df["fastest_decline"].sum() == 10


class TestHhVsPopulation:
    def test_returns_dataframe(self, tables):
        assert isinstance(hf.hh_vs_population(tables), pd.DataFrame)

    def test_hh_outgrew_population(self, tables):
        df = hf.hh_vs_population(tables)
        assert df.attrs["hh_growth_vs_pop_2022"] > 0

    def test_base_year_is_100(self, tables):
        df = hf.hh_vs_population(tables)
        base = df[df["census_year"] == 1971]
        assert abs(base.iloc[0]["hh_index"] - 100) < 1
        assert abs(base.iloc[0]["population_index"] - 100) < 1


class TestImpliedDemand:
    def test_additional_hh_positive(self, tables):
        df = hf.implied_demand(tables)
        assert df.attrs["additional_hh_2022"] > 0

    def test_additional_hh_gt_500k(self, tables):
        df = hf.implied_demand(tables)
        assert df.attrs["additional_hh_2022"] > 500_000


class TestNationalSummary:
    def test_returns_dict(self, tables):
        assert isinstance(hf.national_summary(tables), dict)

    def test_has_expected_keys(self, tables):
        s = hf.national_summary(tables)
        assert {"latest_avg_household_size", "additional_hh_due_to_size_decline"}.issubset(s)

    def test_additional_hh_gt_500k(self, tables):
        s = hf.national_summary(tables)
        assert s["additional_hh_due_to_size_decline"] > 500_000
