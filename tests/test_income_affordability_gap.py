"""Tests for the Day 12 income & affordability gap module."""
from __future__ import annotations

import pytest
import pandas as pd

from src.indicators import income_affordability_gap as iag


@pytest.fixture(scope="module")
def tables():
    from src.database.repository import load_tables
    t, _ = load_tables("csv")
    return t


class TestIncomeTrend:
    def test_returns_dataframe(self, tables):
        assert isinstance(iag.income_trend(tables), pd.DataFrame)

    def test_has_latest_attrs(self, tables):
        df = iag.income_trend(tables)
        assert df.attrs["latest_year"] == 2024
        assert df.attrs["latest_income"] > 0

    def test_income_grew_since_2016(self, tables):
        df = iag.income_trend(tables)
        assert df.attrs["change_since_2016_pct"] > 0

    def test_all_income_positive(self, tables):
        df = iag.income_trend(tables)
        assert (df["disposable_income_per_person"] > 0).all()


class TestRentIncomeRatio:
    def test_returns_dataframe(self, tables):
        assert isinstance(iag.rent_income_ratio(tables), pd.DataFrame)

    def test_has_expected_columns(self, tables):
        df = iag.rent_income_ratio(tables)
        assert {"county", "year", "avg_monthly_rent", "rent_income_ratio"}.issubset(df.columns)

    def test_26_counties_in_latest(self, tables):
        df = iag.rent_income_ratio(tables)
        latest = df[df["year"] == df["year"].max()]
        assert latest["county"].nunique() == 26

    def test_ratio_in_valid_range(self, tables):
        df = iag.rent_income_ratio(tables)
        assert (df["rent_income_ratio"] > 0).all()
        assert (df["rent_income_ratio"] < 1).all()


class TestPriceIncomeIndex:
    def test_returns_dataframe(self, tables):
        assert isinstance(iag.price_income_index(tables), pd.DataFrame)

    def test_base_year_is_100(self, tables):
        df = iag.price_income_index(tables)
        base = df[df["year"] == 2016]
        if not base.empty:
            assert abs(base.iloc[0]["rppi_index_2016"] - 100) < 1
            assert abs(base.iloc[0]["income_index_2016"] - 100) < 1

    def test_rppi_outpaced_income(self, tables):
        df = iag.price_income_index(tables)
        latest = df.iloc[-1]
        assert latest["rppi_vs_income_ratio"] > 1

    def test_has_attrs(self, tables):
        df = iag.price_income_index(tables)
        assert df.attrs["base_year"] == 2016


class TestCountyAffordabilityGap:
    def test_returns_26_rows(self, tables):
        df = iag.county_affordability_gap(tables)
        assert len(df) == 26

    def test_dublin_highest_ratio(self, tables):
        df = iag.county_affordability_gap(tables)
        assert df.iloc[0]["county"] == "Dublin"

    def test_has_expected_columns(self, tables):
        df = iag.county_affordability_gap(tables)
        assert {"county", "rent_income_ratio", "avg_monthly_rent"}.issubset(df.columns)

    def test_ratio_in_valid_range(self, tables):
        df = iag.county_affordability_gap(tables)
        assert (df["rent_income_ratio"] > 0).all()
        assert (df["rent_income_ratio"] < 1).all()


class TestNationalSummary:
    def test_returns_dict(self, tables):
        assert isinstance(iag.national_summary(tables), dict)

    def test_dublin_highest_rent_county(self, tables):
        s = iag.national_summary(tables)
        assert s["highest_rent_county"] == "Dublin"

    def test_income_grew(self, tables):
        s = iag.national_summary(tables)
        assert s["income_change_since_2016_pct"] > 0

    def test_rppi_outpaced_income(self, tables):
        s = iag.national_summary(tables)
        assert s["rppi_vs_income_ratio_latest"] > 1
